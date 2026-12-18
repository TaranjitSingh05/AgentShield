import { asText } from "../domain/view.js";

export function PlainText({ value }) {
  return <pre className="plain-text">{asText(value)}</pre>;
}
