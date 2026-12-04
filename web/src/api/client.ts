import { agentsApi } from "./endpoints/agents";
import { backupApi } from "./endpoints/backup";
import { calendarApi } from "./endpoints/calendar";
import { jobsApi } from "./endpoints/jobs";
import { curationApi } from "./endpoints/curation";
import { dailyApi } from "./endpoints/daily";
import { emailApi } from "./endpoints/email";
import { gitApi } from "./endpoints/git";
import { hygieneApi } from "./endpoints/hygiene";
import { importsApi } from "./endpoints/imports";
import { memoryApi } from "./endpoints/memory";
import { notesApi } from "./endpoints/notes";
import { readingApi } from "./endpoints/reading";
import { searchApi } from "./endpoints/search";
import { settingsApi } from "./endpoints/settings";
import { sharesApi } from "./endpoints/shares";
import { tasksApi } from "./endpoints/tasks";
import { weeklyApi } from "./endpoints/weekly";

export { csrfToken } from "./endpoints/http";

export const api = {
  ...searchApi,
  ...notesApi,
  ...readingApi,
  ...settingsApi,
  ...jobsApi,
  ...curationApi,
  ...memoryApi,
  ...importsApi,
  ...dailyApi,
  ...hygieneApi,
  ...agentsApi,
  ...calendarApi,
  ...tasksApi,
  ...emailApi,
  ...sharesApi,
  ...gitApi,
  ...weeklyApi,
  ...backupApi,
};
