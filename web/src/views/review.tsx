import { useSignal } from "@preact/signals";
import { useEffect } from "preact/hooks";

import { api } from "../api/client";
import type { ReviewCard } from "../api/types";
import { Page } from "../components/app/page";
import { navigate, pushToast } from "../store";

export function ReviewView() {
  const cards = useSignal<ReviewCard[]>([]);
  const position = useSignal(0);
  const total = useSignal(0);
  const error = useSignal("");
  const finished = useSignal(false);

  useEffect(() => {
    let cancelled = false;
    api
      .reviewsDue(20)
      .then((data) => {
        if (cancelled) return;
        cards.value = data.items;
        total.value = data.items.length;
      })
      .catch((cause: unknown) => {
        if (!cancelled) {
          error.value = cause instanceof Error ? cause.message : String(cause);
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const card = cards.value[position.value];

  async function answer(result: "remembered" | "forgot" | "later") {
    if (!card) return;
    try {
      await api.answerReview(card.id, result);
      const rest = cards.value.filter((item) => item.id !== card.id);
      cards.value = rest;
      if (rest.length === 0) {
        finished.value = true;
        position.value = 0;
      } else {
        position.value = Math.min(position.value, rest.length - 1);
      }
      pushToast(
        result === "remembered"
          ? "Remembered"
          : result === "forgot"
            ? "Will show again tomorrow"
            : "Snoozed",
      );
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    }
  }

  function skip() {
    if (!card || cards.value.length < 2) return;
    const rest = cards.value.filter((item) => item.id !== card.id);
    position.value = (position.value + 1) % rest.length;
    cards.value = [...rest, card];
  }

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement | null;
      if (target?.tagName === "INPUT" || target?.tagName === "TEXTAREA") return;
      if (event.key === "1") void answer("remembered");
      if (event.key === "2") void answer("forgot");
      if (event.key === "3") void answer("later");
      if (event.key === "s") skip();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  return (
    <Page
      class="review-page"
      title="Review"
      description={
        cards.value.length > 0
          ? `${cards.value.length} highlight${cards.value.length === 1 ? "" : "s"} due today`
          : "Spaced repeats of the passages you saved."
      }
    >
      {error.value ? <p class="muted">{error.value}</p> : null}
      {finished.value || (!card && total.value === 0) ? (
        <div class="empty">
          Nothing due. Highlights return in 1, 3, 7, 21 or 60 days.
        </div>
      ) : null}
      {card ? (
        <>
          <p class="muted">
            Card {Math.min(position.value + 1, cards.value.length)} of{" "}
            {cards.value.length} today
          </p>
          <div class="panel review-card">
            <blockquote>“{card.quote}”</blockquote>
            {card.comment ? <p>{card.comment}</p> : null}
            <p class="muted">
              <a
                href={`/reader?path=${encodeURIComponent(card.path)}`}
                onClick={(event) => {
                  event.preventDefault();
                  navigate({ name: "reader", path: card.path });
                }}
              >
                {card.path}
              </a>
              {card.orphaned ? " · orphaned" : ""}
            </p>
          </div>
          <div class="toolbar">
            <button class="button" type="button" onClick={() => answer("remembered")}>
              1 · Remembered
            </button>
            <button class="button ghost" type="button" onClick={() => answer("forgot")}>
              2 · Forgot
            </button>
            <button class="button ghost" type="button" onClick={() => answer("later")}>
              3 · Later
            </button>
            <button class="button ghost" type="button" onClick={skip}>
              Skip
            </button>
          </div>
          <p class="muted">
            Keys 1, 2 and 3 work anywhere; a skipped card stays in today's set.
          </p>
        </>
      ) : null}
    </Page>
  );
}
