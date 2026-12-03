import { beforeEach, describe, expect, it } from "vitest";

import {
  clearAll,
  enqueueCapture,
  enqueueSave,
  pendingCount,
  queueFor,
  refreshStatuses,
  syncStatus,
} from "./offline";
import type { NoteResponse } from "../api/types";

const NOTE: NoteResponse = {
  path: "notes/a.md",
  text: "body",
  raw: "---\ntags: []\n---\nbody",
  sha: "abc",
  modified: "2026-12-03T00:00:00Z",
  tags: [],
  title: "",
  url: "",
  author: "",
  status: "",
};

describe("offline queue", () => {
  beforeEach(async () => {
    await clearAll();
  });

  it("deduplicates a capture by content hash", async () => {
    const first = await enqueueCapture("the same thought", ["ops"]);
    const second = await enqueueCapture("the same thought", ["ops"]);

    expect(second.id).toBe(first.id);
    expect(pendingCount.value).toBe(1);
  });

  it("tracks a pending note edit", async () => {
    await enqueueSave(NOTE, "new body");
    await refreshStatuses();

    expect((await queueFor("notes/a.md"))?.kind).toBe("save");
    expect(syncStatus.value["notes/a.md"]).toBe("pending");
  });

  it("clears the queue", async () => {
    await enqueueCapture("one", []);
    await clearAll();

    expect(pendingCount.value).toBe(0);
    expect(await queueFor("notes/a.md")).toBeNull();
  });
});
