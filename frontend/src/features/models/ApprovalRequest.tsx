import type { ReactNode } from "react";
import type { AccessRequestValue } from "@/api/types";

interface ApprovalRequestProps {
  readonly request: AccessRequestValue;
  readonly isReviewedByHand: boolean | null;
  readonly userName: string | null;
  readonly modelPage: string;
}

/** Where the account's request for access stands, with what is left to do about it. */
export function ApprovalRequest({ request, isReviewedByHand, userName, modelPage }: ApprovalRequestProps): ReactNode {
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
    default: {
      const unknown: never = request;
      throw new TypeError(`Unknown access request: ${String(unknown)}`);
    }
  }
}
