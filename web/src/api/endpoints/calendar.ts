import { getJson, postJson } from "./http";

export type FeedStatus = {
  enabled: boolean;
  created: string;
};

export type FeedToken = {
  token: string;
  path: string;
  created: string;
};

export const calendarApi = {
  downloadCalendar: async () => {
    const response = await fetch("/api/calendar.ics", {
      headers: { Accept: "text/calendar" },
      credentials: "same-origin",
    });
    if (!response.ok) {
      throw new Error(`${response.status} ${response.statusText}`);
    }
    return {
      blob: await response.blob(),
      filename: "engram.ics",
    };
  },
  feedStatus: () => getJson<FeedStatus>("/api/calendar/feed"),
  createFeed: () => postJson<FeedToken>("/api/calendar/feed", {}),
  revokeFeed: () => postJson<FeedStatus>("/api/calendar/feed/revoke", {}),
};
