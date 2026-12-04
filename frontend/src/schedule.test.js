import { describe, test, expect } from "vitest";
import { parseClassTime, makeCalendarEvents } from "./schedule";

describe("parseClassTime", () => {
  test("reads the days and the times of a normal class", () => {
    const time = parseClassTime("WF 11:00 AM - 12:15 PM");
    expect(time).toEqual({ days: [3, 5], start: "11:00", end: "12:15" });
  });

  test("changes pm hours to 24 hour time", () => {
    const time = parseClassTime("MW 1:30 PM - 2:45 PM");
    expect(time.start).toBe("13:30");
    expect(time.end).toBe("14:45");
  });

  test("12 pm stays 12 and 12 am becomes 00", () => {
    expect(parseClassTime("MW 12:00 PM - 1:15 PM").start).toBe("12:00");
    expect(parseClassTime("MW 12:00 AM - 1:15 AM").start).toBe("00:00");
  });

  test("T is tuesday, R is thursday and one digit hours get a 0", () => {
    const time = parseClassTime("TR 9:00 AM - 10:15 AM");
    expect(time.days).toEqual([2, 4]);
    expect(time.start).toBe("09:00");
  });

  test("gives null when there is no time", () => {
    expect(parseClassTime(undefined)).toBeNull();
    expect(parseClassTime("")).toBeNull();
    expect(parseClassTime("TBA")).toBeNull();
  });

  test("gives null when a letter is not a day", () => {
    expect(parseClassTime("XY 11:00 AM - 12:15 PM")).toBeNull();
  });

  // the sample course in api.js is written like this, so it never shows in the calendar
  test("does not understand 2:00-3:15 PM without spaces", () => {
    expect(parseClassTime("TR 2:00-3:15 PM")).toBeNull();
  });
});

describe("makeCalendarEvents", () => {
  const course = {
    id: 1,
    code: "CS 560",
    name: "Machine Learning",
    time: "TR 2:00 PM - 3:15 PM",
  };

  test("a class repeats on its days", () => {
    const result = makeCalendarEvents([course], []);
    expect(result.length).toBe(1);
    expect(result[0].title).toBe("CS 560");
    expect(result[0].fullName).toBe("CS 560 Machine Learning");
    expect(result[0].daysOfWeek).toEqual([2, 4]);
    expect(result[0].startTime).toBe("14:00");
    expect(result[0].endTime).toBe("15:15");
  });

  test("a class with a time we cannot read is left out", () => {
    const badCourse = { ...course, time: "TBA" };
    expect(makeCalendarEvents([badCourse], [])).toEqual([]);
  });

  test("an event goes in the all day row on its date", () => {
    const event = {
      event_id: 7,
      event_name: "Career Fair",
      event_date: "2026-12-01",
      event_time: "14:00",
    };
    const result = makeCalendarEvents([], [event]);
    expect(result[0].allDay).toBe(true);
    expect(result[0].start).toBe("2026-12-01");
    expect(result[0].title).toBe("Career Fair");
  });

  test("no classes and no events gives an empty list", () => {
    expect(makeCalendarEvents([], [])).toEqual([]);
  });
});
