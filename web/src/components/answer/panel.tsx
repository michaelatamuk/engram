import { AnswerSources } from "./sources";
import { useAnswer } from "./use-answer";

export function AnswerPanel({
  question,
  request,
}: {
  question: string;
  request: number;
}) {
  const {
    text,
    sources,
    status,
    error,
    feedback,
    unsupported,
    copy,
    save,
    sendFeedback,
    check,
  } = useAnswer(question, request);

  if (status.value === "idle") {
    return null;
  }

  return (
    <div
      class={`panel answer ${status.value}`}
      aria-busy={status.value === "streaming"}
    >
      <h2>Answer</h2>
      <p class="visually-hidden" aria-live="polite">
        {status.value === "streaming"
          ? "Generating an answer"
          : status.value === "done"
            ? "Answer ready"
            : ""}
      </p>

      {status.value === "error" ? (
        <>
          <p class="muted">
            The answer model is unavailable. Search still works.
          </p>
          <p class="muted">{error.value}</p>
        </>
      ) : (
        <>
          <div class="answer-text">{text.value}</div>
          {status.value === "streaming" ? <span class="caret" /> : null}
          {status.value === "done" ? (
            <>
              <div class="answer-actions">
                <button class="button ghost" type="button" onClick={copy}>
                  Copy with sources
                </button>
                <button class="button ghost" type="button" onClick={save}>
                  Save as note
                </button>
              </div>
              <div class="answer-actions">
                <button class="button ghost" type="button" onClick={check}>
                  Check citations
                </button>
              </div>
              {unsupported.value.length > 0 ? (
                <div class="panel warning">
                  <h2>Not supported by the sources</h2>
                  <ul>
                    {unsupported.value.map((line) => (
                      <li key={line}>{line}</li>
                    ))}
                  </ul>
                </div>
              ) : null}
              <div class="answer-actions">
                <button
                  class="button ghost"
                  type="button"
                  disabled={feedback.value !== null}
                  onClick={() => sendFeedback(true)}
                >
                  {feedback.value === "useful" ? "Marked useful" : "Useful"}
                </button>
                <button
                  class="button ghost"
                  type="button"
                  disabled={feedback.value !== null}
                  onClick={() => sendFeedback(false)}
                >
                  {feedback.value === "not" ? "Marked not useful" : "Not useful"}
                </button>
              </div>
            </>
          ) : null}
        </>
      )}

      <AnswerSources sources={sources.value} status={status.value} />
    </div>
  );
}
