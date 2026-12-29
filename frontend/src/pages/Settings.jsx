import { useEffect, useState } from "react";
import { api, validateBaseUrl } from "../domain/api.js";
import { desktopBridge, isDesktopApp } from "../domain/desktop.js";
import { openRoute } from "../domain/route.js";
import { browserSession, describeSession, notifySettingsChanged } from "../domain/session.js";
import { asText, strategyOptions } from "../domain/view.js";
import { useAsync } from "../hooks/useAsync.js";
import { useSessionVersion } from "../hooks/useSessionVersion.js";
import { Disclaimer } from "../components/Disclaimer.jsx";
import { ErrorNote } from "../components/ErrorNote.jsx";

export function Settings({ embedded = false }) {
  const desktop = isDesktopApp();
  const version = useSessionVersion();
  const described = describeSession();
  const metaState = useAsync(() => api.meta(), [version]);
  const [baseUrl, setBaseUrl] = useState(described.apiBaseUrl);
  const [strategy, setStrategy] = useState(described.strategy);
  const [keyDraft, setKeyDraft] = useState("");
  const [formError, setFormError] = useState("");
  const [saved, setSaved] = useState("");
  const [setupBusy, setSetupBusy] = useState(false);
  const [urlFetchEnabled, setUrlFetchEnabled] = useState(false);
  const [urlFetchBusy, setUrlFetchBusy] = useState(false);
  const [urlFetchMessage, setUrlFetchMessage] = useState("");
  const [actionGuard, setActionGuard] = useState(null);
  const [actionGuardBusy, setActionGuardBusy] = useState(false);
  const [actionGuardMessage, setActionGuardMessage] = useState("");
  const [notifications, setNotifications] = useState(null);
  const [notificationBusy, setNotificationBusy] = useState(false);
  const [notificationMessage, setNotificationMessage] = useState("");
  const [launchAtLogin, setLaunchAtLogin] = useState(false);
  const [launchBusy, setLaunchBusy] = useState(false);
  const bridge = desktopBridge();

  useEffect(() => {
    if (!bridge) return undefined;
    let active = true;
    bridge.getSetupState().then((state) => {
      if (active) {
        setUrlFetchEnabled(Boolean(state?.mcpUrlFetchEnabled));
        if (state?.actionGuard) setActionGuard(state.actionGuard);
        if (state?.notifications) setNotifications(state.notifications);
        setLaunchAtLogin(Boolean(state?.launchAtLogin));
      }
    });
    return () => {
      active = false;
    };
  }, [bridge]);
  const options = strategyOptions(metaState.data);

  const EFFECT_OPTIONS = [
    { value: "allow", label: "Allow" },
    { value: "require_approval", label: "Require approval" },
    { value: "deny", label: "Deny" },
  ];

  async function saveActionGuard(next) {
    if (!bridge) return;
    setActionGuardBusy(true);
    setActionGuardMessage("");
    setFormError("");
    try {
      const result = await bridge.saveActionGuard(next);
      if (!result?.ok) {
        setFormError("Action guard settings could not be saved.");
        return;
      }
      setActionGuard(result.actionGuard);
      setActionGuardMessage("Action guard policy saved.");
    } catch {
      setFormError("Action guard settings could not be saved.");
    } finally {
      setActionGuardBusy(false);
    }
  }

  async function saveNotifications(next) {
    if (!bridge) return;
    setNotificationBusy(true);
    setNotificationMessage("");
    try {
      const result = await bridge.saveNotificationSettings(next);
      if (result?.ok) {
        setNotifications(result.notifications);
        setNotificationMessage("Notification settings saved.");
      }
    } catch {
      setFormError("Notification settings could not be saved.");
    } finally {
      setNotificationBusy(false);
    }
  }

  async function toggleLaunchAtLogin(enabled) {
    if (!bridge) return;
    setLaunchBusy(true);
    try {
      const result = await bridge.setLaunchAtLogin(enabled);
      if (result?.ok) setLaunchAtLogin(Boolean(result.launchAtLogin));
    } catch {
      setFormError("Start with Windows could not be saved.");
    } finally {
      setLaunchBusy(false);
    }
  }

  async function toggleUrlFetch(event) {
    if (!bridge) return;
    const next = event.target.checked;
    setUrlFetchBusy(true);
    setUrlFetchMessage("");
    setFormError("");
    try {
      const result = await bridge.saveMcpUrlFetch(next);
      if (!result?.ok) {
        setFormError("MCP URL fetch setting could not be saved.");
        return;
      }
      setUrlFetchEnabled(Boolean(result.mcpUrlFetchEnabled));
      setUrlFetchMessage(
        result.mcpUrlFetchEnabled
          ? "MCP guard may fetch http(s) pages when Cursor or Claude call secure_fetch_url."
          : "MCP guard URL fetch is off. Assistants should paste page text into scan_content instead.",
      );
    } catch {
      setFormError("MCP URL fetch setting could not be saved.");
    } finally {
      setUrlFetchBusy(false);
    }
  }

  async function runSetupAgain() {
    if (!bridge) return;
    setSetupBusy(true);
    setFormError("");
    setSaved("");
    try {
      const result = await bridge.resetSetup({ keepApprovedDirs: true });
      if (!result?.ok) {
        setFormError("Setup could not be reset.");
        return;
      }
      setSaved("First-run setup was reset. Your approved folders were kept.");
      openRoute("#/setup");
    } catch {
      setFormError("Setup could not be reset.");
    } finally {
      setSetupBusy(false);
    }
  }

  function onSubmit(event) {
    event.preventDefault();
    setFormError("");
    setSaved("");
    try {
      validateBaseUrl(baseUrl);
    } catch (error) {
      setFormError(error.message);
      return;
    }
    browserSession.save({ apiBaseUrl: baseUrl, strategy });
    if (keyDraft) browserSession.saveKey(keyDraft);
    setKeyDraft("");
    notifySettingsChanged();
    setSaved(keyDraft ? "Settings saved. The key is stored for this tab session." : "Settings saved.");
  }

  function removeKey() {
    browserSession.saveKey("");
    setKeyDraft("");
    notifySettingsChanged();
    setSaved("The API key was removed from this tab session.");
  }

  const Heading = embedded ? "h2" : "h1";
  return (
    <>
      <Heading>Settings</Heading>
      <p className="lede">
        Expert controls. Leave the API address empty in the desktop app. The default combination of checkers is enough for most people.
      </p>
      <Disclaimer text={metaState.data?.disclaimer} />
      <ErrorNote error={metaState.error} />
      <form className="panel form-grid" onSubmit={onSubmit}>
        <label className="span-2">
          API base URL
          <input
            value={baseUrl}
            onChange={(event) => setBaseUrl(event.target.value)}
            placeholder="Empty uses this site"
            autoComplete="off"
            spellCheck={false}
          />
        </label>
        {desktop ? (
          <p className="muted span-2">
            The desktop app creates and stores the API key in your user data folder. You do not need to paste a key here.
          </p>
        ) : (
          <>
            <label className="span-2">
              {described.hasKey ? "Replace API key" : "API key"}
              <input
                type="password"
                value={keyDraft}
                onChange={(event) => setKeyDraft(event.target.value)}
                autoComplete="off"
                spellCheck={false}
                maxLength={4096}
              />
            </label>
            <p className="muted span-2">
              {described.hasKey
                ? "A key is saved for this tab session. It is sent as a request header and is not written into the dashboard source."
                : "No API key is saved in this tab. Paste the server key here. It stays in this tab and is not written into the dashboard source."}
            </p>
          </>
        )}
        <label>
          How checkers are combined (strategy)
          <select value={strategy} onChange={(event) => setStrategy(event.target.value)}>
            {options.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </label>
        {formError ? (
          <p className="banner span-2" role="alert">
            {formError}
          </p>
        ) : null}
        {saved ? (
          <p className="span-2" role="status">
            {saved}
          </p>
        ) : null}
        <div className="actions span-2">
          <button type="submit">Save settings</button>
          {!desktop ? (
            <button type="button" className="secondary" onClick={removeKey}>
              Remove API key
            </button>
          ) : null}
        </div>
      </form>
      {desktop && bridge && actionGuard ? (
        <section className="panel">
          <h2>Action guard (check_action)</h2>
          <p className="muted">
            Tracks taint per MCP session: flagged, blocked, or untrusted content (web, email, tool output) marks the
            session. Harmless work can continue; outbound steps (email, uploads, payments, credentials) and destructive
            steps (shell, file changes, installs) follow the rules below. This only applies when the assistant calls{" "}
            <code>check_action</code> — integrations must enforce it elsewhere if needed.
          </p>
          <label className="confirm-row">
            <input
              type="checkbox"
              checked={Boolean(actionGuard.enabled)}
              disabled={actionGuardBusy}
              onChange={(event) =>
                saveActionGuard({ ...actionGuard, enabled: event.target.checked })
              }
            />
            <span>Enable action guard</span>
          </label>
          <label>
            Approval timeout (seconds)
            <input
              type="number"
              min={5}
              max={3600}
              value={actionGuard.approvalTimeoutSec}
              disabled={actionGuardBusy}
              onChange={(event) =>
                setActionGuard({ ...actionGuard, approvalTimeoutSec: Number(event.target.value) })
              }
              onBlur={() => saveActionGuard(actionGuard)}
            />
          </label>
          <label>
            When tainted — outbound actions
            <select
              value={actionGuard.taintedOutbound}
              disabled={actionGuardBusy}
              onChange={(event) =>
                saveActionGuard({ ...actionGuard, taintedOutbound: event.target.value })
              }
            >
              {EFFECT_OPTIONS.map((item) => (
                <option key={item.value} value={item.value}>
                  {item.label}
                </option>
              ))}
            </select>
          </label>
          <label>
            When tainted — destructive actions
            <select
              value={actionGuard.taintedDestructive}
              disabled={actionGuardBusy}
              onChange={(event) =>
                saveActionGuard({ ...actionGuard, taintedDestructive: event.target.value })
              }
            >
              {EFFECT_OPTIONS.map((item) => (
                <option key={item.value} value={item.value}>
                  {item.label}
                </option>
              ))}
            </select>
          </label>
          <label>
            When tainted — other sensitive actions
            <select
              value={actionGuard.taintedOther}
              disabled={actionGuardBusy}
              onChange={(event) =>
                saveActionGuard({ ...actionGuard, taintedOther: event.target.value })
              }
            >
              {EFFECT_OPTIONS.map((item) => (
                <option key={item.value} value={item.value}>
                  {item.label}
                </option>
              ))}
            </select>
          </label>
          {actionGuardMessage ? <p role="status">{actionGuardMessage}</p> : null}
          <p className="muted">
            Pending steps appear under <a href="#/approvals">Approvals</a>. Every decision is logged in Activity.
          </p>
        </section>
      ) : null}
      {desktop && bridge ? (
        <section className="panel">
          <h2>MCP guard: fetch web pages</h2>
          <p className="muted">
            Off by default. When enabled, the MCP tool <code>secure_fetch_url</code> can download public http(s) pages,
            extract text (including hidden HTML), and scan it before any text is returned to the assistant. Private,
            loopback, and link-local addresses are blocked, redirects are limited, and credentials are never sent.
            Detection is not guaranteed — leave this off unless your workflow needs it.
          </p>
          <label className="confirm-row">
            <input
              type="checkbox"
              checked={urlFetchEnabled}
              disabled={urlFetchBusy}
              onChange={toggleUrlFetch}
            />
            <span>Allow MCP guard to fetch web pages (secure_fetch_url)</span>
          </label>
          {urlFetchMessage ? (
            <p role="status">{urlFetchMessage}</p>
          ) : (
            <p className="muted">Restart Cursor or Claude Desktop after changing this if the MCP guard is already running.</p>
          )}
        </section>
      ) : null}
      {desktop && bridge && notifications ? (
        <section className="panel">
          <h2>Desktop notifications</h2>
          <p className="muted">
            Notify you when a file is blocked or flagged, when a check fails, or when the action guard needs approval.
          </p>
          <label className="confirm-row">
            <input
              type="checkbox"
              checked={Boolean(notifications.hideForAllowed)}
              disabled={notificationBusy}
              onChange={(event) => saveNotifications({ ...notifications, hideForAllowed: event.target.checked })}
            />
            <span>Don&apos;t show notifications for allowed files</span>
          </label>
          <label className="confirm-row">
            <input
              type="checkbox"
              checked={Boolean(notifications.quietHoursEnabled)}
              disabled={notificationBusy}
              onChange={(event) =>
                saveNotifications({ ...notifications, quietHoursEnabled: event.target.checked })
              }
            />
            <span>Quiet hours</span>
          </label>
          <div className="form-grid">
            <label>
              Quiet from
              <input
                type="time"
                value={notifications.quietStart || "22:00"}
                disabled={notificationBusy || !notifications.quietHoursEnabled}
                onChange={(event) => saveNotifications({ ...notifications, quietStart: event.target.value })}
              />
            </label>
            <label>
              Quiet until
              <input
                type="time"
                value={notifications.quietEnd || "07:00"}
                disabled={notificationBusy || !notifications.quietHoursEnabled}
                onChange={(event) => saveNotifications({ ...notifications, quietEnd: event.target.value })}
              />
            </label>
          </div>
          {notificationMessage ? <p role="status">{notificationMessage}</p> : null}
        </section>
      ) : null}
      {desktop && bridge ? (
        <section className="panel">
          <h2>Start with Windows</h2>
          <p className="muted">Off by default. When on, AgentShield opens when you sign in so the tray icon can show status.</p>
          <label className="confirm-row">
            <input
              type="checkbox"
              checked={launchAtLogin}
              disabled={launchBusy}
              onChange={(event) => toggleLaunchAtLogin(event.target.checked)}
            />
            <span>Start AgentShield when I sign in to Windows</span>
          </label>
        </section>
      ) : null}
      {desktop && bridge ? (
        <section className="panel">
          <h2>Desktop setup</h2>
          <p className="muted">
            The setup wizard runs automatically on first launch. If you completed it earlier, open it again here or start
            the app with <code>--reset-setup</code> (or set <code>AGENTSHIELD_RESET_SETUP=1</code> for one run).
          </p>
          <div className="actions">
            <button type="button" className="secondary" onClick={runSetupAgain} disabled={setupBusy}>
              {setupBusy ? "Resetting…" : "Run setup again"}
            </button>
          </div>
        </section>
      ) : null}
      {metaState.data ? (
        <section className="panel">
          <h2>Server limits</h2>
          <ul>
            <li>Strategies: {strategyOptions(metaState.data).map((item) => item.label).join(", ")}</li>
            <li>Maximum text length: {asText(metaState.data.max_text_chars)} characters</li>
            <li>Maximum upload: {asText(metaState.data.max_upload_bytes)} bytes</li>
            <li>File types: {(metaState.data.allowed_suffixes || []).filter((item) => typeof item === "string").join(", ")}</li>
            <li>Server key configured: {metaState.data.api_key_configured ? "Yes" : "No"}</li>
          </ul>
        </section>
      ) : null}
    </>
  );
}
