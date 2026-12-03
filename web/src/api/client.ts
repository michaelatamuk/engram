import { jobsApi } from "./endpoints/jobs";
import { curationApi } from "./endpoints/curation";
import { memoryApi } from "./endpoints/memory";
import { notesApi } from "./endpoints/notes";
import { readingApi } from "./endpoints/reading";
import { searchApi } from "./endpoints/search";
import { settingsApi } from "./endpoints/settings";

export { csrfToken } from "./endpoints/http";

export const api = {
  ...searchApi,
  ...notesApi,
  ...readingApi,
  ...settingsApi,
  ...jobsApi,
  ...curationApi,
  ...memoryApi,
};
