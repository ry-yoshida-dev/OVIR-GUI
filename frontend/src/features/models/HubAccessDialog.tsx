import { type ReactNode, useEffect, useRef, useState } from "react";
import { api, errorMessage } from "@/api/client";
import type { AccessRequestValue, WeightsAccessPayload } from "@/api/types";
import { Dialog } from "@/components/Dialog";
import { CheckGlyph, GlobeGlyph, KeyGlyph, LockGlyph } from "@/components/Glyphs";

interface HubAccessDialogProps {
  readonly initial: WeightsAccessPayload;
  readonly onDone: (isGranted: boolean) => void;
}

type LoginMethod = "browser" | "token";

type Stage =
  | { kind: "login" }
  | { kind: "waiting"; userCode: string; verificationUrl: string }
  | { kind: "approval"; userName: string | null; request: AccessRequestValue; isReviewedByHand: boolean | null };

const TOKEN_PAGE = "https://huggingface.co/settings/tokens";
/** How often an open dialog asks the hub again while the owner's approval is awaited. */
const APPROVAL_CHECK_MS = 5000;

const LOGIN_METHODS: readonly {
  value: LoginMethod;
  title: string;
  description: string;
  glyph: ReactNode;
}[] = [
  { value: "browser", title: "Browser", description: "Approve online", glyph: <GlobeGlyph /> },
  { value: "token", title: "Access token", description: "Paste a token", glyph: <KeyGlyph /> },
];

function stageOf(access: WeightsAccessPayload): Stage {
  return access.access === "approval_needed"
    ? {
        kind: "approval",
        userName: access.user_name,
        request: access.request ?? "unclear",
        isReviewedByHand: access.is_reviewed_by_hand,
      }
    : { kind: "login" };
}

/**
 * Leads through what downloading weights shared on request needs: logging in to Hugging Face, with the browser or
 * an access token, and the owner's approval of the account, telling whether it is to be requested, awaited or was
 * declined. While approval is awaited it asks the hub again by itself, and closes with true once the weights can be
 * downloaded.
 */
export function HubAccessDialog({ initial, onDone }: HubAccessDialogProps) {
  const repository = initial.repository;
  const modelPage = `https://huggingface.co/${repository}`;
  const [stage, setStage] = useState<Stage>(() => stageOf(initial));
  const [method, setMethod] = useState<LoginMethod>("browser");
  const [token, setToken] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [isBusy, setIsBusy] = useState(false);
  const isClosed = useRef(false);
  const waitingCode = useRef<string | null>(null);

  // Closing the dialog while a browser login waits stops the server from waiting for it.
  useEffect(
    () => () => {
      if (waitingCode.current !== null) void api.cancelBrowserLogin(waitingCode.current).catch(() => undefined);
    },
    [],
  );

  const close = (isGranted: boolean) => {
    if (isClosed.current) return;
    isClosed.current = true;
    onDone(isGranted);
  };

  const check = async () => {
    const access = await api.weightsAccess(repository);
    if (access.access === "granted" || access.access === "unknown") {
      close(true);
      return;
    }
    setStage(stageOf(access));
  };

  const isAwaitingApproval = stage.kind === "approval" && stage.request !== "declined";
  const checkRef = useRef(check);
  useEffect(() => {
    checkRef.current = check;
  });
  useEffect(() => {
    if (!isAwaitingApproval) return;
    const timer = window.setInterval(() => {
      checkRef.current().catch(() => {
        // A failed check is answered by the next one.
      });
    }, APPROVAL_CHECK_MS);
    return () => window.clearInterval(timer);
  }, [isAwaitingApproval]);

  const run = async (action: () => Promise<void>) => {
    setIsBusy(true);
    setError(null);
    try {
      await action();
    } catch (caught) {
      setError(errorMessage(caught));
    } finally {
      setIsBusy(false);
    }
  };

  const logInWithBrowser = async () => {
    // The tab is opened within the click, so the browser does not block it, and sent to the page once it is known.
    const tab = window.open("", "_blank");
    try {
      const login = await api.startBrowserLogin();
      if (isClosed.current) {
        await api.cancelBrowserLogin(login.user_code);
        tab?.close();
        return;
      }
      if (tab !== null) {
        tab.opener = null;
        tab.location.href = login.verification_url;
      }
      setStage({ kind: "waiting", userCode: login.user_code, verificationUrl: login.verification_url });
      waitingCode.current = login.user_code;
      try {
        await api.finishBrowserLogin(login.user_code);
      } finally {
        waitingCode.current = null;
      }
    } catch (caught) {
      tab?.close();
      setStage({ kind: "login" });
      throw caught;
    }
    await check();
  };

  const logIn = () =>
    run(async () => {
      if (method === "browser") {
        await logInWithBrowser();
        return;
      }
      await api.logInWithToken(token);
      setToken("");
      await check();
    });

  const logOut = () =>
    run(async () => {
      await api.logOutOfHub();
      setStage({ kind: "login" });
    });

  const isLoggedIn = stage.kind === "approval";
  const isWaiting = stage.kind === "waiting";
  const isDeclined = stage.kind === "approval" && stage.request === "declined";
  const approvalClass = isDeclined ? "is-blocked" : isLoggedIn ? "is-current" : "is-waiting";

  return (
    <Dialog title="Hugging Face access" onClose={() => close(false)} width={420}>
      <div className="hub-access-lead">
        <span className="hub-access-lock">
          <LockGlyph />
        </span>
        <span>
          <div className="hub-access-lead-title">This model is shared on request</div>
          <div className="hub-access-repository">
            <a href={modelPage} target="_blank" rel="noreferrer">
              {repository}
            </a>{" "}
            on Hugging Face
          </div>
        </span>
      </div>
      <ol className="hub-access-steps">
        <li className={`hub-access-step ${isLoggedIn ? "is-done" : "is-current"}`}>
          <span className="hub-access-mark">{isLoggedIn ? <CheckGlyph /> : "1"}</span>
          <span className="hub-access-step-title">
            {isLoggedIn ? "Logged in to Hugging Face" : "Log in to Hugging Face"}
          </span>
          <div className="hub-access-step-body">
            {stage.kind === "approval" ? (
              <div className="hub-access-account">
                <span className="hub-access-avatar">{(stage.userName ?? "?").slice(0, 1).toUpperCase()}</span>
                <b className="grow">{stage.userName ?? "Unknown account"}</b>
                <button className="ghost small" disabled={isBusy} onClick={() => void logOut()}>
                  Log Out
                </button>
              </div>
            ) : (
              <>
                <span className="hint">Log in with</span>
                <div className="export-purposes hub-access-methods" role="radiogroup" aria-label="Log in with">
                  {LOGIN_METHODS.map((entry) => (
                    <button
                      key={entry.value}
                      type="button"
                      role="radio"
                      aria-checked={entry.value === method}
                      className={`export-purpose${entry.value === method ? " active" : ""}`}
                      disabled={isWaiting || isBusy}
                      onClick={() => {
                        setMethod(entry.value);
                        setError(null);
                      }}
                    >
                      {entry.glyph}
                      <span className="export-purpose-text">
                        <span className="export-purpose-title">{entry.title}</span>
                        <span className="export-purpose-description">{entry.description}</span>
                      </span>
                    </button>
                  ))}
                </div>
                <div className="hub-access-method-area">
                  {stage.kind === "waiting" ? (
                    <>
                      <div className="hub-access-pending">
                        <span className="hub-access-spinner" />
                        <span className="grow">
                          Login code: <b className="mono hub-access-code">{stage.userCode}</b>
                        </span>
                        <a className="external" href={stage.verificationUrl} target="_blank" rel="noreferrer">
                          Reopen
                        </a>
                      </div>
                      <span className="hint">Approve this code in the new tab. Enter it if asked.</span>
                    </>
                  ) : method === "browser" ? (
                    error === null ? (
                      <span className="muted">
                        Hugging Face opens in a new tab. Approve this app there, then come back here.
                      </span>
                    ) : (
                      <span className="error-text">{error}</span>
                    )
                  ) : (
                    <>
                      <input
                        type="password"
                        className={error === null ? "mono" : "mono is-invalid"}
                        placeholder="hf_…"
                        aria-label="Access token"
                        autoComplete="off"
                        value={token}
                        onChange={(event) => {
                          setToken(event.target.value);
                          setError(null);
                        }}
                        onKeyDown={(event) => {
                          if (event.key === "Enter" && token.trim() !== "") void logIn();
                        }}
                      />
                      {error === null ? (
                        <span className="hint">
                          <a className="external" href={TOKEN_PAGE} target="_blank" rel="noreferrer">
                            Create a token
                          </a>{" "}
                          with Read permission.
                        </span>
                      ) : (
                        <span className="error-text">{error}</span>
                      )}
                    </>
                  )}
                </div>
                <div className="hub-access-actions">
                  <button
                    className="primary"
                    disabled={isWaiting || isBusy || (method === "token" && token.trim() === "")}
                    onClick={() => void logIn()}
                  >
                    Log In
                  </button>
                </div>
              </>
            )}
          </div>
        </li>
        <li className={`hub-access-step ${approvalClass}`}>
          <span className="hub-access-mark">{isDeclined ? "!" : "2"}</span>
          <span className="hub-access-step-title">Access approved</span>
          {stage.kind === "approval" && (
            <div className="hub-access-step-body">
              <ApprovalRequest
                request={stage.request}
                isReviewedByHand={stage.isReviewedByHand}
                userName={stage.userName}
                modelPage={modelPage}
              />
              {error !== null && <span className="error-text">{error}</span>}
            </div>
          )}
        </li>
      </ol>
    </Dialog>
  );
}

interface ApprovalRequestProps {
  readonly request: AccessRequestValue;
  readonly isReviewedByHand: boolean | null;
  readonly userName: string | null;
  readonly modelPage: string;
}

/** Where the account's request for access stands, with what is left to do about it. */
function ApprovalRequest({ request, isReviewedByHand, userName, modelPage }: ApprovalRequestProps) {
  const modelPageLink = (
    <a className="external" href={modelPage} target="_blank" rel="noreferrer">
      Model page
    </a>
  );
  switch (request) {
    case "not_sent":
      return (
        <>
          <span className="muted">
            {isReviewedByHand === false
              ? "Fill in the request form on the model page. Access is granted as soon as you submit it."
              : "Fill in the request form on the model page. The owner reviews each request by hand, which can take a few days."}
          </span>
          <div className="hub-access-request is-open">
            <span className="hub-access-dot" />
            <span className="grow">Not requested yet</span>
            <button
              className="primary small external"
              onClick={() => window.open(modelPage, "_blank", "noopener,noreferrer")}
            >
              Request Access
            </button>
          </div>
        </>
      );
    case "pending":
      return (
        <>
          <span className="muted">
            Hugging Face emails you when the owner approves it. This dialog goes on by itself; you can also close it
            and run again later.
          </span>
          <div className="hub-access-request is-pending">
            <span className="hub-access-spinner" />
            <span className="grow">Waiting for the owner&apos;s review</span>
            {modelPageLink}
          </div>
        </>
      );
    case "declined":
      return (
        <>
          <span className="muted">
            The owner did not approve <b>{userName ?? "this account"}</b>. Choose another model in the Model Library.
          </span>
          <div className="hub-access-request is-declined">
            <span className="hub-access-dot" />
            <span className="grow">Request declined</span>
            {modelPageLink}
          </div>
        </>
      );
    case "unclear":
      return (
        <>
          <span className="muted">
            Request access on{" "}
            <a className="external" href={modelPage} target="_blank" rel="noreferrer">
              the model page
            </a>
            . The owner approves it on Hugging Face.
          </span>
          <div className="hub-access-request is-open">
            <span className="hub-access-dot" />
            <span className="grow">Not approved yet</span>
          </div>
        </>
      );
  }
}
