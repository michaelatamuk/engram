import type { Digest } from "../../api/types";
import { link, Section } from "./primitives";

export function OpenTasks({
  tasks,
  busy,
  onComplete,
}: {
  tasks: Digest["tasks"];
  busy: string;
  onComplete: (path: string, task: string) => void;
}) {
  return (
    <Section title="Open tasks">
      <ul>
        {tasks.map((item) => {
          const key = `${item.path}:${item.task}`;
          return (
            <li class="task-row" key={`${item.path}-${item.task}`}>
              <div class="task-text">
                {item.task}{" "}
                <span class="muted">
                  ({link(item.path)}){item.due ? ` · due ${item.due}` : ""}
                  {item.repeat ? ` · repeats ${item.repeat}` : ""}
                </span>
              </div>
              <button
                class="chip"
                type="button"
                disabled={busy === key}
                onClick={() => onComplete(item.path, item.task)}
              >
                {busy === key ? "Saving…" : "Done"}
              </button>
            </li>
          );
        })}
      </ul>
    </Section>
  );
}

export function ProjectsInMotion({ projects }: { projects: Digest["projects"] }) {
  return (
    <Section title="Projects in motion">
      <ul>
        {projects.map((item) => (
          <li key={item.project}>
            {item.project} <span class="muted">· {item.notes} notes</span>
          </li>
        ))}
      </ul>
    </Section>
  );
}

export function Meetings({ items }: { items: Digest["meetings"] }) {
  return (
    <Section title="Upcoming meetings">
      <ul>
        {items.map((item) => (
          <li key={item.path}>
            <span class="muted">{item.start}</span> {item.summary}{" "}
            <span class="muted">
              ({link(item.path)})
              {item.location ? ` · ${item.location}` : ""}
            </span>
          </li>
        ))}
      </ul>
    </Section>
  );
}

export function Reminders({ items }: { items: Digest["reminders"] }) {
  return (
    <Section title="Coming up">
      <ul>
        {items.map((item) => (
          <li key={item.path}>
            {item.title}{" "}
            <span class="muted">
              · {item.days === 0 ? "today" : `in ${item.days} days`} ·{" "}
              {item.date}
            </span>
          </li>
        ))}
      </ul>
    </Section>
  );
}

export function OnThisDay({ items }: { items: Digest["on_this_day"] }) {
  return (
    <Section title="On this day">
      <ul>
        {items.map((item) => (
          <li key={item.path}>
            <span class="muted">{item.created.slice(0, 10)}</span> {link(item.path)}
          </li>
        ))}
      </ul>
    </Section>
  );
}

export function ZeroResults({ items }: { items: Digest["zero_results"] }) {
  return (
    <Section title="Questions with no answer">
      <ul>
        {items.map((item) => (
          <li key={item.text}>
            “{item.text}” <span class="muted">· {item.attempts}x</span>
          </li>
        ))}
      </ul>
    </Section>
  );
}

export function Serendipity({ path }: { path: NonNullable<Digest["serendipity"]> }) {
  return (
    <Section title="Worth revisiting">
      <p>{link(path)}</p>
    </Section>
  );
}

export function SavedSearches({ items }: { items: Digest["saved"] }) {
  return (
    <Section title="Saved searches">
      <ul>
        {items.map((item) => (
          <li key={item.name}>
            {item.name} <span class="muted">· {item.count} results</span>
            {item.stale ? <span class="muted"> · stale</span> : null}
          </li>
        ))}
      </ul>
    </Section>
  );
}

export function Reviews({ items }: { items: Digest["reviews"] }) {
  return (
    <Section title="Reviews due">
      <ul>
        {items.map((item) => (
          <li key={item.id}>
            “{item.quote}” <span class="muted">({link(item.path)})</span>
          </li>
        ))}
      </ul>
    </Section>
  );
}

export function DigestEmpty({ digest }: { digest: Digest }) {
  const empty =
    digest.recent.length === 0 &&
    digest.tasks.length === 0 &&
    digest.meetings.length === 0 &&
    digest.reminders.length === 0 &&
    digest.projects.length === 0 &&
    digest.on_this_day.length === 0 &&
    digest.zero_results.length === 0 &&
    digest.saved.length === 0 &&
    (digest.reviews?.length ?? 0) === 0 &&
    !digest.serendipity;
  if (empty) {
    return (
      <div class="empty">
        Nothing to resurface yet. Capture or write a note.
      </div>
    );
  }
  return null;
}
