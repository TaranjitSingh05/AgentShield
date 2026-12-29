import fs from "node:fs";
import os from "node:os";
import path from "node:path";

export const APPROVED_FOLDER_HINT =
  "Create a dedicated folder for documents your assistant may read (for example Documents\\AgentShield\\approved) and choose that folder instead.";

const REPO_MARKERS = [
  ".git",
  ".svn",
  ".hg",
  "package.json",
  "package-lock.json",
  "pnpm-lock.yaml",
  "yarn.lock",
  "pyproject.toml",
  "setup.py",
  "Cargo.toml",
  "go.mod",
  "pom.xml",
  "composer.json",
  "Gemfile",
  "build.gradle",
  "build.gradle.kts",
];

const BROWSER_PROFILE_DIR_NAMES = new Set([
  "user data",
  "mozilla",
  "firefox",
  "bravesoftware",
  "microsoft edge",
  "opera software",
  "google",
  "chromium",
]);

const PASSWORD_STORE_FILE_NAMES = new Set([
  "login data",
  "logins.json",
  "key3.db",
  "key4.db",
  "cert9.db",
  "signons.sqlite",
  "cookies",
  "web data",
  "local state",
]);

function normalized(folderPath) {
  return path.resolve(String(folderPath || ""));
}

export function isDriveRoot(folderPath) {
  const resolved = normalized(folderPath);
  const parsed = path.parse(resolved);
  if (process.platform === "win32") {
    if (!parsed.root) return false;
    const bare = resolved.replace(/[\\/]+$/, "");
    const rootBare = parsed.root.replace(/[\\/]+$/, "");
    return bare.toLowerCase() === rootBare.toLowerCase();
  }
  return resolved === parsed.root;
}

export function isUserHomeDirectory(folderPath) {
  return normalized(folderPath) === path.resolve(os.homedir());
}

export function hasProjectOrRepoMarker(folderPath) {
  const resolved = normalized(folderPath);
  try {
    if (!fs.statSync(resolved).isDirectory()) return false;
  } catch {
    return false;
  }
  return REPO_MARKERS.some((marker) => fs.existsSync(path.join(resolved, marker)));
}

function matchesSecretPattern(name) {
  const lowered = String(name || "").toLowerCase();
  if (lowered === ".env" || lowered.startsWith(".env.")) return true;
  const patterns = ["*.pem", "*.key", "id_rsa*", "credentials*", "*.pfx", "*.kdbx"];
  return patterns.some((pattern) => fnmatch(lowered, pattern));
}

function fnmatch(name, pattern) {
  const escaped = pattern.replace(/[.+^${}()|[\]\\]/g, "\\$&").replace(/\*/g, ".*").replace(/\?/g, ".");
  return new RegExp(`^${escaped}$`, "i").test(name);
}

export function isSecretLikeName(name) {
  const lowered = String(name || "").toLowerCase().trim();
  if (lowered === ".git") return true;
  if (PASSWORD_STORE_FILE_NAMES.has(lowered)) return true;
  return matchesSecretPattern(lowered);
}

export function folderContainsSecretLikeEntries(folderPath, { maxEntries = 4000 } = {}) {
  let seen = 0;
  const stack = [normalized(folderPath)];
  while (stack.length) {
    const current = stack.pop();
    let entries;
    try {
      entries = fs.readdirSync(current, { withFileTypes: true });
    } catch {
      continue;
    }
    for (const entry of entries) {
      seen += 1;
      if (seen > maxEntries) return true;
      if (isSecretLikeName(entry.name) || BROWSER_PROFILE_DIR_NAMES.has(entry.name.toLowerCase())) {
        return true;
      }
      if (entry.isDirectory()) {
        stack.push(path.join(current, entry.name));
      }
    }
    if (seen > maxEntries) break;
  }
  return false;
}

export function assessFolderForApproval(folderPath) {
  const resolved = normalized(folderPath);
  let stats;
  try {
    stats = fs.statSync(resolved);
  } catch {
    return {
      ok: false,
      reason: "folder not found",
      message: `That folder was not found. ${APPROVED_FOLDER_HINT}`,
    };
  }
  if (!stats.isDirectory()) {
    return {
      ok: false,
      reason: "not a folder",
      message: `That path is not a folder. ${APPROVED_FOLDER_HINT}`,
    };
  }
  if (isDriveRoot(resolved)) {
    return {
      ok: false,
      reason: "drive root not allowed",
      message: `Entire drives cannot be approved. ${APPROVED_FOLDER_HINT}`,
    };
  }
  if (isUserHomeDirectory(resolved)) {
    return {
      ok: false,
      reason: "home folder not allowed",
      message: `Your whole user profile folder cannot be approved. ${APPROVED_FOLDER_HINT}`,
    };
  }
  if (hasProjectOrRepoMarker(resolved)) {
    return {
      ok: false,
      reason: "project or repo root not allowed",
      message: `This folder looks like a code project or git repository root. ${APPROVED_FOLDER_HINT}`,
    };
  }
  if (folderContainsSecretLikeEntries(resolved)) {
    return {
      ok: false,
      reason: "secret-like files present",
      message: `This folder already contains secret or credential files (such as .env, keys, or .git). ${APPROVED_FOLDER_HINT}`,
    };
  }
  return { ok: true, reason: "", message: "" };
}

export function validateApprovedDirs(approvedDirs) {
  const valid = [];
  const issues = [];
  for (const entry of approvedDirs || []) {
    const dir = String(entry || "").trim();
    if (!dir) continue;
    const assessment = assessFolderForApproval(dir);
    if (assessment.ok) {
      valid.push(path.resolve(dir));
    } else {
      issues.push(assessment.message || assessment.reason);
    }
  }
  return { valid, issues };
}