import type {
  DuplicatePair,
  Fact,
  WhyRecord,
} from "../../api/endpoints/memory";

type Busy = { value: string };

export function FactList({
  items,
  busy,
  onEdit,
  onWhy,
  onForget,
}: {
  items: Fact[] | null;
  busy: Busy;
  onEdit: (item: Fact) => void;
  onWhy: (key: string) => void;
  onForget: (key: string) => void;
}) {
  if (items === null) return null;
  if (items.length === 0) {
    return <p class="muted">Nothing remembered for that query.</p>;
  }
  return (
    <ul>
      {items.map((item) => (
        <li key={item.path}>
          <strong>{item.key}</strong>{" "}
          <span class="muted">
            {item.text} · {item.path} · {item.scope}
            {item.remind ? ` · ${item.remind}` : ""}
            {item.expires ? ` · until ${item.expires}` : ""}
            {item.confirmed
              ? ` · strength ${item.strength.toFixed(2)}`
              : ""}
          </span>{" "}
          <button
            class="chip"
            type="button"
            disabled={busy.value !== ""}
            onClick={() => onEdit(item)}
          >
            Edit
          </button>{" "}
          <button
            class="chip"
            type="button"
            disabled={busy.value !== ""}
            onClick={() => onWhy(item.key)}
          >
            Why
          </button>{" "}
          <button
            class="chip"
            type="button"
            disabled={busy.value !== ""}
            onClick={() => onForget(item.key)}
          >
            Forget
          </button>
        </li>
      ))}
    </ul>
  );
}

export function StaleFacts({
  items,
  busy,
  onEdit,
  onConfirm,
  onForget,
}: {
  items: Fact[] | null;
  busy: Busy;
  onEdit: (item: Fact) => void;
  onConfirm: (key: string) => void;
  onForget: (key: string) => void;
}) {
  if (items === null) return null;
  if (items.length === 0) {
    return <p class="muted">Nothing needs a review.</p>;
  }
  return (
    <div class="panel">
      <h4>Facts to review</h4>
      <ul>
        {items.map((item) => (
          <li key={item.path}>
            <strong>{item.key}</strong>{" "}
            <span class="muted">
              {item.text} · confirmed {item.confirmed || "never"} · strength{" "}
              {item.strength.toFixed(2)}
            </span>{" "}
            <button
              class="chip"
              type="button"
              disabled={busy.value !== ""}
              onClick={() => onEdit(item)}
            >
              Edit
            </button>{" "}
            <button
              class="chip"
              type="button"
              disabled={busy.value !== ""}
              onClick={() => onConfirm(item.key)}
            >
              Confirm
            </button>{" "}
            <button
              class="chip"
              type="button"
              disabled={busy.value !== ""}
              onClick={() => onForget(item.key)}
            >
              Forget
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}

export function DuplicateFacts({
  items,
  busy,
  onMerge,
}: {
  items: DuplicatePair[] | null;
  busy: Busy;
  onMerge: (keep: string, drop: string) => void;
}) {
  if (items === null) return null;
  if (items.length === 0) {
    return <p class="muted">No duplicate facts found.</p>;
  }
  return (
    <div class="panel">
      <h4>Possible duplicates</h4>
      <ul>
        {items.map((item) => (
          <li key={`${item.keep.path}:${item.drop.path}`}>
            <strong>{item.keep.key}</strong>{" "}
            <span class="muted">
              vs {item.drop.key} · {Math.round(item.score * 100)}% similar
            </span>{" "}
            <button
              class="chip"
              type="button"
              disabled={busy.value !== ""}
              onClick={() => onMerge(item.keep.key, item.drop.key)}
            >
              Keep {item.keep.key}
            </button>{" "}
            <button
              class="chip"
              type="button"
              disabled={busy.value !== ""}
              onClick={() => onMerge(item.drop.key, item.keep.key)}
            >
              Keep {item.drop.key}
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}

export function WhyPanel({ record }: { record: WhyRecord | null }) {
  if (!record) return null;
  return (
    <div class="panel">
      <h3>{record.key}</h3>
      <p class="muted">
        {record.path} · {record.scope} · created {record.created.slice(0, 10)} ·
        source {record.source}
        {record.valid_from
          ? ` · valid from ${record.valid_from.slice(0, 10)}`
          : ""}
        {record.expires ? ` · expires ${record.expires}` : ""}
        {record.supersedes
          ? ` · supersedes ${record.supersedes.slice(0, 12)}`
          : ""}
      </p>
      {record.forgotten ? (
        <p class="muted">
          Forgotten{record.reason ? `: ${record.reason}` : ""}
        </p>
      ) : (
        <p>{record.text}</p>
      )}
      <p class="muted">Revisions</p>
      <ul>
        {record.revisions.map((revision) => (
          <li key={revision.sha}>
            <span class="muted">
              {revision.sha.slice(0, 12)} · {revision.created}
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}
