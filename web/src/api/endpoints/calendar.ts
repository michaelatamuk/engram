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
};
