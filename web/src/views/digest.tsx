import { useSignal } from "@preact/signals";

import { api } from "../api/client";
import { Page } from "../components/app/page";
import {
  DigestEmpty,
  Meetings,
  OnThisDay,
  OpenTasks,
  ProjectsInMotion,
  Reminders,
  Reviews,
  SavedSearches,
  Serendipity,
  ZeroResults,
} from "../components/digest/sections";
import { useDigest } from "../hooks/use-digest";
import { captureOpen, navigate, pushToast } from "../store";

export function DigestView() {
  const { data, error, stats } = useDigest();
  const busyTask = useSignal("");
  const weeklyBusy = useSignal(false);

  if (error.value) {
    return (
      <div class="panel">
        <h2>Could not load the digest</h2>
        <p class="muted">{error.value}</p>
      </div>
    );
  }

  if (!data.value) {
    return (
      <>
        <div class="skeleton" />
        <div class="skeleton" />
      </>
    );
  }

  const digest = data.value;
  const dateLabel = new Date(`${digest.date}T12:00:00`).toLocaleDateString(
    undefined,
    { weekday: "long", day: "numeric", month: "long" },
  );

  const downloadDigest = async () => {
    const result = await api.exportDigest();
    const blob = new Blob([result.text], { type: result.media });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = result.filename;
    anchor.click();
    URL.revokeObjectURL(url);
  };

  const completeTask = async (path: string, task: string) => {
    const key = `${path}:${task}`;
    busyTask.value = key;
    try {
      const result = await api.completeTask(path, task);
      data.value = await api.digest();
      pushToast(
        result.completed
          ? "Task completed"
          : `Next due ${result.due}`,
      );
      error.value = "";
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    } finally {
      busyTask.value = "";
    }
  };

  const writeWeekly = async () => {
    weeklyBusy.value = true;
    try {
      const result = await api.writeWeekly();
      pushToast(`Weekly review ${result.week}`);
      navigate({ name: "note", path: result.path });
      error.value = "";
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    } finally {
      weeklyBusy.value = false;
    }
  };

  if (stats.value?.welcome_only) {
    return (
      <div class="onboarding">
        <span class="mark" aria-hidden="true" />
        <h1>Your knowledge base is empty</h1>
        <p class="muted">
          Capture a thought, drop a markdown file anywhere on this page, or give
          engram a link to read. Everything lands in the inbox and is indexed
          immediately.
        </p>
        <div class="toolbar">
          <button
            class="button"
            type="button"
            onClick={() => {
              captureOpen.value = true;
            }}
          >
            Capture something
          </button>
          <button
            class="button ghost"
            type="button"
            onClick={() => {
              captureOpen.value = true;
            }}
          >
            Add a link
          </button>
        </div>
        <p class="muted">
          You can also write files into <code>{stats.value.vault}</code> and run
          a reindex from Settings.
        </p>
      </div>
    );
  }

  return (
    <Page
      class="today-page"
      title="Today"
      description={dateLabel}
      actions={
        <div class="page-actions">
          <button class="button ghost" type="button" onClick={downloadDigest}>
            Export digest
          </button>
          <button
            class="button"
            type="button"
            disabled={weeklyBusy.value}
            onClick={() => void writeWeekly()}
          >
            {weeklyBusy.value ? "Writing…" : "Write weekly review"}
          </button>
        </div>
      }
    >

      {digest.tasks.length > 0 ? (
        <OpenTasks
          tasks={digest.tasks}
          busy={busyTask.value}
          onComplete={(path, task) => void completeTask(path, task)}
        />
      ) : null}

      {digest.meetings?.length > 0 ? (
        <Meetings items={digest.meetings} />
      ) : null}

      {digest.reminders.length > 0 ? (
        <Reminders items={digest.reminders} />
      ) : null}

      {digest.projects.length > 0 ? (
        <ProjectsInMotion projects={digest.projects} />
      ) : null}

      {digest.on_this_day.length > 0 ? <OnThisDay items={digest.on_this_day} /> : null}

      {digest.zero_results.length > 0 ? (
        <ZeroResults items={digest.zero_results} />
      ) : null}

      {digest.serendipity ? <Serendipity path={digest.serendipity} /> : null}

      {digest.saved.length > 0 ? <SavedSearches items={digest.saved} /> : null}

      {digest.reviews?.length > 0 ? <Reviews items={digest.reviews} /> : null}

      <DigestEmpty digest={digest} />
    </Page>
  );
}
