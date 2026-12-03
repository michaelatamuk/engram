export { cacheNote, cachedNote } from "./cache";
export type { FlushResult, QueueItem, SyncState } from "./queue";
export {
  clearAll,
  enqueueCapture,
  enqueueSave,
  enqueueUrl,
  flushQueue,
  isOfflineError,
  markQueue,
  online,
  pendingCount,
  queueFor,
  queuePreview,
  refreshStatuses,
  removeQueue,
  syncStatus,
} from "./queue";

import { flushQueue, online, refreshStatuses } from "./queue";

if (typeof window !== "undefined") {
  window.addEventListener("online", () => {
    online.value = true;
    void flushQueue();
  });
  window.addEventListener("offline", () => {
    online.value = false;
  });
  void refreshStatuses();
}
