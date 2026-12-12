import { useEffect, useState } from "react";
import ReviewExplorer from "../components/ReviewExplorer";
import { fetchInstructorAverages, postReview, getProfessors } from "../api";
import NavBar from "../components/NavBar";
import styles from "./ProfessorPage.module.css";

const allTags = [
  "Easy A",
  "Extra Credit offered",
  "Lax Grading",
  "Best for this course",
  "High failure rate",
  "Grade booster",
  "Technical elective",
];

const maxCharacters = 500;

export default function ProfessorPage({ goTo, professorId }) {
  const [professor, setProfessor] = useState(null);
  const [averages, setAverages] = useState(null);
  const [reloads, setReloads] = useState(0);
  const [ratingError, setRatingError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [notice, setNotice] = useState("");

  // write review form
  const [showForm, setShowForm] = useState(false);
  const [rating, setRating] = useState(5);
  const [title, setTitle] = useState("");
  const [comment, setComment] = useState("");
  const [tags, setTags] = useState([]);
  const [anonymous, setAnonymous] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    setProfessor(null);

    getProfessors().then((data) => {
      for (let i = 0; i < data.length; i++) {
        if (data[i].professor_id === professorId) {
          setProfessor(data[i]);
        }
      }
    });
  }, [professorId]);

  useEffect(() => {
    let active = true;
    setRatingError("");
    fetchInstructorAverages()
      .then((data) => {
        if (active) setAverages(data);
      })
      .catch((err) => {
        if (active) setRatingError(err.message);
      });
    return () => {
      active = false;
    };
  }, [professorId, reloads]);

  function toggleTag(name) {
    if (tags.includes(name)) {
      setTags(tags.filter((t) => t !== name));
    } else {
      setTags([...tags, name]);
    }
  }

  async function handleSubmit(e) {
    e.preventDefault();
    if (submitting) return;
    setNotice("");

    if (title.trim() === "") {
      setError("Please add a title.");
      return;
    }
    if (comment.trim().length === 0) {
      setError("Please write a review.");
      return;
    }
    if (comment.trim().length > maxCharacters) {
      setError("Review is over " + maxCharacters + " characters.");
      return;
    }

    setSubmitting(true);
    try {
      await postReview({
        kind: "educational",
        instructor_id: Number(professorId),
        rating: Number(rating),
        title: title.trim(),
        comment: comment.trim(),
        tags: tags,
        anonymous: anonymous,
      });
      setReloads((count) => count + 1);
      setNotice("Review submitted successfully.");

      // clear the form
      setTitle("");
      setComment("");
      setTags([]);
      setAnonymous(false);
      setRating(5);
      setError("");
      setShowForm(false);
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  }

  if (professor === null) {
    return (
      <div className={styles.page}>
        <NavBar goTo={goTo} />
        <p className={styles.empty}>Loading...</p>
      </div>
    );
  }

  const summary = averages?.[professorId];
  const ratingCount = summary?.count ?? 0;
  const average = summary ? Number(summary.average).toFixed(1) : "N/A";

  let tagPills = [];
  for (let i = 0; i < allTags.length; i++) {
    let picked = tags.includes(allTags[i]);
    tagPills.push(
      <button
        key={allTags[i]}
        type="button"
        onClick={() => toggleTag(allTags[i])}
        className={picked ? styles.pill + " " + styles.pillPicked : styles.pill}
      >
        {allTags[i]}
      </button>,
    );
  }

  const characters = comment.length;

  return (
    <div className={styles.page}>
      <NavBar goTo={goTo} />

      <div className={styles.content}>
        <button className={styles.backButton} onClick={() => goTo("reviews")}>
          ← Back to search
        </button>

        {/* professor info and big score */}
        <div className={styles.header}>
          <div className={styles.bigScore}>
            <span className={styles.bigNumber}>{average}</span>
            <span className={styles.outOf}>{ratingCount > 0 ? "/ 5" : ""}</span>
          </div>
          <div>
            <h1 className={styles.name}>{professor.professor_name}</h1>
            <p className={styles.meta}>
              {professor.professor_department} | {professor.office_location}
            </p>
            <p className={styles.meta}>Based on {ratingCount} ratings</p>
          </div>
        </div>

        <div className={styles.toolbar}>
          <button
            className={styles.primaryButton}
            disabled={submitting}
            onClick={() => setShowForm(!showForm)}
          >
            {showForm ? "Cancel" : "Write a Review"}
          </button>
        </div>

        {/* write review form */}
        {showForm && (
          <form className={styles.form} onSubmit={handleSubmit}>
            <h3 className={styles.formTitle}>
              Rate {professor.professor_name}
            </h3>
            {error && <p className={styles.error}>{error}</p>}

            <p className={styles.label}>Rating</p>
            <select
              className={styles.input}
              aria-label="Rating"
              value={rating}
              onChange={(e) => setRating(e.target.value)}
            >
              <option value={5}>5 - Excellent</option>
              <option value={4}>4 - Good</option>
              <option value={3}>3 - Okay</option>
              <option value={2}>2 - Poor</option>
              <option value={1}>1 - Awful</option>
            </select>

            <p className={styles.label}>Title</p>
            <input
              className={styles.input}
              maxLength={40}
              placeholder="Short title"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
            />

            <p className={styles.label}>
              Your review ({characters}/{maxCharacters} characters)
            </p>
            <textarea
              className={styles.input + " " + styles.textarea}
              maxLength={maxCharacters}
              placeholder="Describe your experience with this professor."
              value={comment}
              onChange={(e) => setComment(e.target.value)}
            />

            <p className={styles.label}>Tags</p>
            <div className={styles.pills}>{tagPills}</div>

            <label className={styles.checkbox}>
              <input
                type="checkbox"
                checked={anonymous}
                onChange={(e) => setAnonymous(e.target.checked)}
              />
              Post anonymously (shows as "Verified Student")
            </label>

            <button
              type="submit"
              className={styles.primaryButton}
              disabled={submitting}
            >
              {submitting ? "Submitting..." : "Submit Review"}
            </button>
          </form>
        )}

        {ratingError && <p role="alert">{ratingError}</p>}
        {notice && <p role="status">{notice}</p>}
        <ReviewExplorer
          key={`${professorId}-${reloads}`}
          kind="educational"
          instructorId={professorId}
        />
      </div>
    </div>
  );
}
