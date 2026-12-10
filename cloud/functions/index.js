/**
 * Dexner BotForge - admin operácie na serveri.
 *
 * Klient posiela Firebase ID token; rola sa overuje tu, nie v desktop appke.
 * Nasadenie: pozri cloud/README.md
 */
const { onCall, HttpsError } = require("firebase-functions/v2/https");
const admin = require("firebase-admin");

admin.initializeApp();
const db = admin.firestore();

const OWNER_ONLY = new Set(["addAdmin", "removeAdmin"]);

async function writeAudit(actor, action, target, details = {}) {
  try {
    await db.collection("admin_audit").add({
      actor: actor || "",
      action,
      target: target || "",
      details,
      at: admin.firestore.FieldValue.serverTimestamp(),
    });
  } catch (e) {
    console.error("audit write failed", e);
  }
}

async function callerRole(request) {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "Prihlás sa.");
  }
  const email = (request.auth.token.email || "").toLowerCase();
  if (!email) {
    throw new HttpsError("permission-denied", "Účet nemá e-mail.");
  }
  const doc = await db.collection("admins").doc(email).get();
  if (!doc.exists) {
    throw new HttpsError("permission-denied", "Nemáš admin rolu.");
  }
  return { email, role: (doc.data() || {}).role || "admin" };
}

function assertOwner(role) {
  if (role !== "owner") {
    throw new HttpsError("permission-denied", "Toto môže len OWNER.");
  }
}

async function ownerCount() {
  const snap = await db.collection("admins").where("role", "==", "owner").get();
  return snap.size;
}

exports.addAdmin = onCall(async (request) => {
  const { email, role } = await callerRole(request);
  assertOwner(role);

  const target = String(request.data.email || "").toLowerCase().trim();
  const newRole = request.data.role === "owner" ? "owner" : "admin";
  if (!target.includes("@")) {
    throw new HttpsError("invalid-argument", "Neplatný e-mail.");
  }
  if (newRole === "owner" && (await ownerCount()) >= 2) {
    throw new HttpsError("failed-precondition", "OWNER už existuje.");
  }

  await db.collection("admins").doc(target).set({
    email: target,
    role: newRole,
    added_at: admin.firestore.FieldValue.serverTimestamp(),
    added_by: email,
  });
  await writeAudit(email, "addAdmin", target, { role: newRole });
  return { ok: true };
});

exports.removeAdmin = onCall(async (request) => {
  const { email, role } = await callerRole(request);
  assertOwner(role);

  const target = String(request.data.email || "").toLowerCase().trim();
  if (target === email) {
    throw new HttpsError("failed-precondition", "Nemôžeš odobrať sám seba.");
  }
  const doc = await db.collection("admins").doc(target).get();
  if (!doc.exists) {
    throw new HttpsError("not-found", "Admin neexistuje.");
  }
  if ((doc.data() || {}).role === "owner") {
    throw new HttpsError("failed-precondition", "OWNER sa nedá odobrať.");
  }
  await db.collection("admins").doc(target).delete();
  await writeAudit(email, "removeAdmin", target, {});
  return { ok: true };
});

exports.setUserDisabled = onCall(async (request) => {
  const { email, role } = await callerRole(request);
  if (!["admin", "owner"].includes(role)) {
    throw new HttpsError("permission-denied", "Nemáš oprávnenie.");
  }
  const uid = String(request.data.uid || "");
  const disabled = Boolean(request.data.disabled);
  if (!uid) {
    throw new HttpsError("invalid-argument", "Chýba uid.");
  }
  await admin.auth().updateUser(uid, { disabled });
  await writeAudit(email, disabled ? "disableUser" : "enableUser", uid,
                   { disabled });
  return { ok: true };
});

exports.deleteUser = onCall(async (request) => {
  const { email, role } = await callerRole(request);
  if (!["admin", "owner"].includes(role)) {
    throw new HttpsError("permission-denied", "Nemáš oprávnenie.");
  }
  const uid = String(request.data.uid || "");
  if (!uid) {
    throw new HttpsError("invalid-argument", "Chýba uid.");
  }
  await admin.auth().deleteUser(uid);
  await writeAudit(email, "deleteUser", uid, {});
  return { ok: true };
});

exports.listAdmins = onCall(async (request) => {
  const { role } = await callerRole(request);
  if (!["admin", "owner"].includes(role)) {
    throw new HttpsError("permission-denied", "Nemáš oprávnenie.");
  }
  const snap = await db.collection("admins").get();
  return {
    admins: snap.docs.map((doc) => ({
      email: doc.id,
      role: (doc.data() || {}).role || "admin",
    })),
  };
});

exports.listUsers = onCall(async (request) => {
  const { role } = await callerRole(request);
  if (!["admin", "owner"].includes(role)) {
    throw new HttpsError("permission-denied", "Nemáš oprávnenie.");
  }
  const limit = Math.min(Number(request.data.limit) || 1000, 1000);
  const result = await admin.auth().listUsers(limit);
  return {
    users: result.users.map((user) => ({
      uid: user.uid,
      email: user.email || "",
      disabled: Boolean(user.disabled),
      created: user.metadata.creationTime
        ? new Date(user.metadata.creationTime).getTime()
        : 0,
      last_login: user.metadata.lastSignInTime
        ? new Date(user.metadata.lastSignInTime).getTime()
        : 0,
      email_verified: Boolean(user.emailVerified),
    })),
  };
});

exports.whoAmI = onCall(async (request) => {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "Prihlás sa.");
  }
  const email = (request.auth.token.email || "").toLowerCase();
  if (!email) {
    return { email: "", role: "" };
  }
  const doc = await db.collection("admins").doc(email).get();
  return {
    email,
    role: doc.exists ? ((doc.data() || {}).role || "admin") : "",
  };
});

const RESET_ERRORS = {
  EMAIL_NOT_FOUND: "Účet s týmto e-mailom neexistuje.",
  INVALID_EMAIL: "Neplatný e-mail.",
  USER_DISABLED: "Tento účet je zakázaný.",
  TOO_MANY_ATTEMPTS_TRY_LATER: "Príliš veľa pokusov. Skús neskôr.",
};

exports.sendResetEmail = onCall(async (request) => {
  const { email: actor } = await callerRole(request);
  const target = String(request.data.email || "").toLowerCase().trim();
  if (!target.includes("@")) {
    throw new HttpsError("invalid-argument", "Neplatný e-mail.");
  }

  const key = (process.env.FIREBASE_WEB_API_KEY || process.env.WEB_API_KEY || "")
    .trim();
  if (!key) {
    throw new HttpsError("failed-precondition",
                         "Server nemá nastavený FIREBASE_WEB_API_KEY.");
  }

  const response = await fetch(
    `https://identitytoolkit.googleapis.com/v1/accounts:sendOobCode?key=${key}`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ requestType: "PASSWORD_RESET", email: target }),
    },
  );
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    const code = (payload.error && payload.error.message) || "";
    throw new HttpsError("internal", RESET_ERRORS[code] || code
      || "Reset hesla sa nepodaril.");
  }

  await writeAudit(actor, "sendResetEmail", target, {});
  return { ok: true };
});

const TELEMETRY_FIELDS = [
  "install", "app", "version", "language", "os", "python", "frozen",
  "node", "bots", "bots_running", "starts_30d", "crashes_30d", "theme",
  "scale", "desktop_notifications", "webhook_alerts", "sent_at",
];

exports.submitTelemetry = onCall(async (request) => {
  if (!request.auth) {
    throw new HttpsError("unauthenticated", "Prihlás sa.");
  }
  const data = request.data || {};
  const clean = {};
  for (const key of TELEMETRY_FIELDS) {
    const value = data[key];
    if (["string", "number", "boolean"].includes(typeof value)) {
      clean[key] = typeof value === "string" ? value.slice(0, 120) : value;
    }
  }
  if (!clean.install) {
    throw new HttpsError("invalid-argument", "Chýba install id.");
  }

  const day = new Date().toISOString().slice(0, 10);
  const counter = db.collection("telemetry_daily")
    .doc(`${request.auth.uid}-${day}`);
  const seen = await counter.get();
  if (seen.exists && Number(seen.data().count || 0) >= 5) {
    throw new HttpsError("resource-exhausted", "Denný limit telemetrie.");
  }
  await counter.set(
    { count: admin.firestore.FieldValue.increment(1), at: new Date() },
    { merge: true },
  );

  await db.collection("telemetry").doc(String(clean.install)).set({
    ...clean,
    uid: request.auth.uid,
    received_at: admin.firestore.FieldValue.serverTimestamp(),
  });
  return { ok: true };
});

exports.getTelemetrySummary = onCall(async (request) => {
  const { role } = await callerRole(request);
  assertOwner(role);

  const snap = await db.collection("telemetry")
    .orderBy("received_at", "desc")
    .limit(500)
    .get();
  const versions = {};
  const languages = {};
  const summary = {
    installs: 0, bots: 0, crashes: 0, starts: 0,
    node: 0, webhook: 0, frozen: 0,
  };
  snap.docs.forEach((doc) => {
    const data = doc.data() || {};
    summary.installs += 1;
    summary.bots += Number(data.bots) || 0;
    summary.crashes += Number(data.crashes_30d) || 0;
    summary.starts += Number(data.starts_30d) || 0;
    if (data.node) summary.node += 1;
    if (data.webhook_alerts) summary.webhook += 1;
    if (data.frozen) summary.frozen += 1;
    const version = String(data.version || "?");
    versions[version] = (versions[version] || 0) + 1;
    const language = String(data.language || "?");
    languages[language] = (languages[language] || 0) + 1;
  });
  return { summary, versions, languages };
});

exports.getAuditLog = onCall(async (request) => {
  const { role } = await callerRole(request);
  if (role !== "owner") {
    throw new HttpsError("permission-denied", "Toto môže len OWNER.");
  }
  const snap = await db.collection("admin_audit")
    .orderBy("at", "desc")
    .limit(100)
    .get();
  return { items: snap.docs.map((doc) => ({ id: doc.id, ...doc.data() })) };
});
