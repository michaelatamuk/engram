import type { Source } from "../../api/types";
import { source } from "../../store";
import type { AnswerStatus } from "./use-answer";

export function AnswerSources({
  sources,
  status,
}: {
  sources: Source[];
  status: AnswerStatus;
}) {
  if (sources.length === 0 || status === "error") {
    return null;
  }

  return (
    <div class="chips">
      {sources.map((item) => (
        <button
          class="chip"
          type="button"
          key={item.n}
          title={`${item.path} › ${item.heading}`}
          onClick={() => {
            source.value = {
              path: item.path,
              start: item.start ?? null,
              end: item.end ?? null,
            };
          }}
        >
          {item.n}
        </button>
      ))}
    </div>
  );
}
