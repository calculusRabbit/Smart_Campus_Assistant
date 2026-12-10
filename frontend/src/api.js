// all the backend calls are in this file
const BASE_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

let accessToken = null;
let currentUser = null;

// remove stale credentials from fake auth placeholder
localStorage.removeItem("token");
localStorage.removeItem("user");

export function getUser() {
  return currentUser;
}

export async function refreshUser() {
  const requestToken = accessToken;
  const data = await (await apiFetch("/me")).json();

  if (requestToken !== null && accessToken === requestToken) {
    currentUser = data;
  }

  return currentUser;
}

let refreshing = null;

// trade HttpOnly refresh cookie for a new access token
// also used on page load, so a refresh keeps you logged in (concurrent callers share one request)
export function restoreSession() {
  if (refreshing === null) {
    refreshing = fetch(BASE_URL + "/refresh", {
      method: "POST",
      credentials: "include",
    })
      .then(async (response) => {
        if (!response.ok) return null;

        const data = await response.json();
        accessToken = data.access_token;
        currentUser = data.user;
        return currentUser;
      })
      .catch(() => null)
      .finally(() => {
        refreshing = null;
      });
  }

  return refreshing;
}

export async function apiFetch(path, options = {}, retried = false) {
  const headers = new Headers(options.headers);
  const requestToken = accessToken;

  if (requestToken !== null) {
    headers.set("Authorization", `Bearer ${requestToken}`);
  }

  const response = await fetch(BASE_URL + path, {
    credentials: "include",
    ...options,
    headers,
  });

  if (!response.ok) {
    if (response.status === 401 && requestToken !== null) {
      // 15 minute access token expired: renew it once, then retry the request
      if (!retried && (await restoreSession()) !== null) {
        return apiFetch(path, options, true);
      }

      if (accessToken === requestToken) {
        accessToken = null;
        currentUser = null;
        window.dispatchEvent(new Event("auth-expired"));
      }
    }

    const body = await response.json().catch(() => null);
    let message = `Request failed (${response.status})`;

    if (typeof body?.detail === "string") {
      message = body.detail;
    } else if (Array.isArray(body?.detail)) {
      message = body.detail
        .map((error) => {
          const field = error.loc.slice(1).join(".");
          return field ? `${field}: ${error.msg}` : error.msg;
        })
        .join("; ");
    }

    const error = new Error(message);
    error.status = response.status;

    const retryAfter = Number(response.headers.get("Retry-After"));

    error.retryAfter = Number.isFinite(retryAfter) ? retryAfter : 0;

    throw error;
  }

  return response;
}

export async function login(username, password, captcha) {
  const response = await apiFetch("/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      username,
      password,
      ...(captcha ? { captcha } : {}),
    }),
  });

  const data = await response.json();
  accessToken = data.access_token;
  currentUser = data.user;
  return currentUser;
}

export async function signup(form) {
  const response = await apiFetch("/signup", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(form),
  });

  return response.json();
}

export async function logout() {
  try {
    if (accessToken !== null) {
      await apiFetch("/logout", { method: "POST" });
    }
  } finally {
    accessToken = null;
    currentUser = null;
  }
}

export async function deleteAccount(password, captcha) {
  await apiFetch("/me", {
    method: "DELETE",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ password, captcha }),
  });

  accessToken = null;
  currentUser = null;
  window.dispatchEvent(new Event("auth-expired"));

  return { message: "Account deactivated successfully." };
}

export async function requestPasswordReset(username, captcha) {
  const response = await apiFetch("/password-reset/request", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, captcha }),
  });
  const data = await response.json();

  return data.message;
}

export async function resetPassword(token, newPassword) {
  await apiFetch("/password-reset/confirm", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ token, new_password: newPassword }),
  });
}

export async function changePassword(currentPassword, newPassword) {
  await apiFetch("/me/password", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      current_password: currentPassword,
      new_password: newPassword,
    }),
  });
}

export async function getEvents() {
  const user = getUser();

  if (user?.id != null) {
    const response = await apiFetch(
      `/students/${user.id}/events/upcoming`,
    );
    const data = await response.json();
    return data.events;
  }

  const res = await fetch(BASE_URL + "/events/upcoming");
  if (!res.ok) {
    throw new Error("Unable to load upcoming campus events.");
  }
  const data = await res.json();
  return data.events;
}

// sample data for when the backend is off, remove later
const sampleProfessors = [
  {
    professor_id: 101,
    professor_name: "Professor Cody",
    professor_department: "Computer Science",
    professor_email: "cody@wsu.edu",
    office_location: "Room 209",
    professor_rating: 4.7,
  },
];

const sampleCourses = [
  {
    id: 1,
    code: "CS 560",
    name: "Machine Learning",
    time: "TR 2:00-3:15 PM",
    room: "Jabara 210",
    professor: "Professor Cody",
    department: "Computer Science",
    credits: 3,
  },
  {
    id: 2,
    code: "CS 598",
    name: "Senior Design Project",
    time: "MW 10:00-11:15 AM",
    room: "RSC 261",
    professor: "Professor Cody",
    department: "Computer Science",
    credits: 3,
  },
];

export async function getCourses() {
  try {
    const res = await fetch(BASE_URL + "/courses");
    const data = await res.json();
    return data.courses;
  } catch {
    return sampleCourses;
  }
}

// recommended events for a student, empty if no interests
export async function getRecommendedEvents(studentId) {
  const response = await apiFetch(
    `/students/${studentId}/recommendations/events`,
  );
  const data = await response.json();
  return data.recommended_events;
}

export async function getInterests(studentId) {
  const response = await apiFetch(`/students/${studentId}/interests`);
  const data = await response.json();
  return data.interests;
}

export async function saveInterests(studentId, interests) {
  const response = await apiFetch(`/students/${studentId}/interests`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ interests }),
  });
  return response.json();
}

export async function sendChat(message) {
  const response = await apiFetch("/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message }),
  });
  return response.json();
}

export async function predictEvent(title, description) {
  const response = await apiFetch("/ml/predict-event", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ title, description }),
  });

  return response.json();
}

export async function getProfessors() {
  try {
    const res = await fetch(BASE_URL + "/professors");
    const data = await res.json();
    return data.professors;
  } catch {
    return sampleProfessors;
  }
}

// TODO: no reviews endpoint yet so reviews are saved in the browser
// change these to fetch() when the backend has it
const sampleReviews = [
  {
    id: 1,
    professor_id: 101,
    course: "CS 598",
    rating: 5,
    title: "Best senior design class",
    comment:
      "Very clear about what he wants and gives feedback every week. Lots of work but you learn a lot.",
    tags: ["Extra Credit offered"],
    author: "student_a",
    anonymous: true,
    date: "2026-09-02",
    upvotes: 12,
    downvotes: 1,
    voters: {},
  },
  {
    id: 2,
    professor_id: 101,
    course: "CS 560",
    rating: 4,
    title: "Hard but fair",
    comment:
      "Exams are tough and the homework takes time, but office hours help a lot.",
    tags: ["High failure rate"],
    author: "student_b",
    anonymous: false,
    date: "2026-05-14",
    upvotes: 5,
    downvotes: 0,
    voters: {},
  },
  {
    id: 3,
    professor_id: 102,
    course: "CS 560",
    rating: 3,
    title: "Okay class",
    comment:
      "Lectures are a bit boring and the slides are hard to follow. Grading is lax though.",
    tags: ["Lax Grading"],
    author: "student_c",
    anonymous: true,
    date: "2025-12-10",
    upvotes: 2,
    downvotes: 2,
    voters: {},
  },
  {
    id: 4,
    professor_id: 102,
    course: "CS 598",
    rating: 2,
    title: "Not organized",
    comment: "Deadlines kept changing and it was hard to know what was due.",
    tags: [],
    author: "student_d",
    anonymous: false,
    date: "2024-04-21",
    upvotes: 1,
    downvotes: 4,
    voters: {},
  },
];

function saveReviews(reviews) {
  localStorage.setItem("reviews_v2", JSON.stringify(reviews));
}

export async function getReviews() {
  const saved = localStorage.getItem("reviews_v2");
  if (saved === null) {
    saveReviews(sampleReviews);
    return sampleReviews;
  }
  return JSON.parse(saved);
}

export async function addReview(review) {
  const reviews = await getReviews();

  // one review per student per professor per course
  for (let i = 0; i < reviews.length; i++) {
    let r = reviews[i];
    if (
      r.author === review.author &&
      r.professor_id === review.professor_id &&
      r.course === review.course
    ) {
      throw new Error("You already reviewed this professor for this class.");
    }
  }

  review.id = Date.now();
  review.date = new Date().toISOString().slice(0, 10);
  review.upvotes = 0;
  review.downvotes = 0;
  review.voters = {};
  reviews.push(review);
  saveReviews(reviews);
  return review;
}

// value is 1 for upvote and -1 for downvote
export async function voteReview(reviewId, username, value) {
  const reviews = await getReviews();

  for (let i = 0; i < reviews.length; i++) {
    let r = reviews[i];
    if (r.id !== reviewId) {
      continue;
    }

    // take away the old vote first
    const oldVote = r.voters[username] || 0;
    if (oldVote === 1) {
      r.upvotes = r.upvotes - 1;
    }
    if (oldVote === -1) {
      r.downvotes = r.downvotes - 1;
    }

    // clicking the same button again removes your vote
    const newVote = oldVote === value ? 0 : value;
    if (newVote === 1) {
      r.upvotes = r.upvotes + 1;
    }
    if (newVote === -1) {
      r.downvotes = r.downvotes + 1;
    }

    if (newVote === 0) {
      delete r.voters[username];
    } else {
      r.voters[username] = newVote;
    }
  }

  saveReviews(reviews);
  return reviews;
}

// submit a professor appointment request
// the professor must approve the request separately
export async function createAppointment(appointment) {
  const response = await apiFetch("/appointments", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(appointment),
  });

  return response.json();
}

// retrieve the student's appointment requests
export async function getStudentAppointments(studentId) {
  const response = await apiFetch(
    "/students/" + encodeURIComponent(studentId) + "/appointments",
  );

  const data = await response.json();
  return data.appointments;
}

// TODO: no group chat backend yet, so this is placeholder data
// change these 3 functions to apiFetch() when the backend has it
// group fields are the same names as the Groups table in the database
const sampleGroups = [
  {
    group_id: 1,
    group_name: "CS 598 Senior Design",
    group_description: "Questions and updates for the class",
    group_type: "class",
  },
  {
    group_id: 2,
    group_name: "Coding Club",
    group_description: "Hackathons, projects and study nights",
    group_type: "club",
  },
  {
    group_id: 3,
    group_name: "Computer Science Majors",
    group_description: "Anything about the CS program",
    group_type: "major",
  },
];

// there is no messages table yet, these field names are our idea for it
const sampleMessages = [
  {
    message_id: 1,
    group_id: 1,
    username: "student_a",
    text: "Does anyone know when the poster is due?",
    sent_at: "2026-11-30T10:15:00",
  },
  {
    message_id: 2,
    group_id: 1,
    username: "student_b",
    text: "I think it was already due, open house is next.",
    sent_at: "2026-11-30T10:18:00",
  },
  {
    message_id: 3,
    group_id: 2,
    username: "student_c",
    text: "Study night this week, who is coming?",
    sent_at: "2026-11-29T18:30:00",
  },
];

// each group also gets its newest message, for the preview in the chat list
export async function getGroups() {
  const groups = [];
  for (let i = 0; i < sampleGroups.length; i++) {
    const messages = await getGroupMessages(sampleGroups[i].group_id);
    const lastMessage = messages[messages.length - 1];
    groups.push({ ...sampleGroups[i], last_message: lastMessage });
  }
  return groups;
}

export async function getGroupMessages(groupId) {
  return sampleMessages.filter((message) => message.group_id === groupId);
}

// new messages are only kept in memory, they are gone after a refresh
export async function sendGroupMessage(groupId, text) {
  const message = {
    message_id: sampleMessages.length + 1,
    group_id: groupId,
    username: currentUser.username,
    text: text,
    sent_at: new Date().toISOString(),
  };
  sampleMessages.push(message);
  return message;
}

function toQuery(params) {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === "" || value === null || value === undefined) continue;
    if (Array.isArray(value)) value.forEach((item) => query.append(key, item));
    else query.set(key, String(value));
  }
  return query.toString();
}

// reviews from the backend: app reviews plus live RateMyProfessors reviews
export async function fetchReviews(params) {
  const response = await apiFetch(`/reviews?${toQuery(params)}`);
  return response.json();
}

export async function fetchReviewOptions() {
  const response = await apiFetch("/reviews/options");
  return response.json();
}

export async function searchReviewTargets(q) {
  const response = await apiFetch(`/reviews/search?${toQuery({ q })}`);
  return response.json();
}

export async function fetchCourseInstructors(courseId) {
  const response = await apiFetch(`/reviews/courses/${courseId}/instructors`);
  const data = await response.json();
  return data.instructors;
}

// { instructorId: { instructor_id, average, count } } from app reviews only
export async function fetchInstructorAverages() {
  const response = await apiFetch("/reviews/averages");
  const data = await response.json();
  return Object.fromEntries(
    data.averages.map((row) => [row.instructor_id, row]),
  );
}

export async function compareProfessors(instructorIds, courseId) {
  const query = toQuery({ instructor_ids: instructorIds, course_id: courseId });
  const response = await apiFetch(`/reviews/compare?${query}`);
  return response.json();
}

export async function postReview(review) {
  const response = await apiFetch("/reviews", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(review),
  });
  return response.json();
}

// value is 1 for upvote, -1 for downvote and 0 to remove your vote
export async function castVote(reviewId, value) {
  const response = await apiFetch(`/reviews/${reviewId}/vote`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ value }),
  });
  return response.json();
}
