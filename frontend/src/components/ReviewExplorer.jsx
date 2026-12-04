import { useEffect, useMemo, useState } from "react";
import { castVote, fetchReviews } from "../api";
import styles from "./ReviewExplorer.module.css";

const DEFAULT_FILTERS = {
  q: "",
  sort: "date",
  order: "desc",
  minRating: "",
  since: "",
  minNet: "",
  tags: [],
};

const DEFAULT_OPTIONS = {
  mixRmp: false,
  rmpInScore: true,
  excludeNegative: false,
  ageOn: false,
  ageYears: "5",
  recentOnly: false,
};

function buildParams(scope, filters, options) {
  const years = Number(options.ageYears);
  return {
    ...scope,
    q: filters.q,
    sort: filters.sort,
    order: filters.order,
    tags: filters.tags,
    since: filters.since,
    min_rating: filters.minRating,
    min_net: filters.minNet,
    mix_rmp: options.mixRmp,
    include_rmp_in_score: options.rmpInScore,
    exclude_negative: options.excludeNegative,
    max_age_years: options.ageOn && years > 0 ? years : "",
    recent_semesters_only: options.recentOnly,
  };
}

function detailsLine(review) {
  return [
    review.author,
    review.submitted ? review.submitted.slice(0, 10) : "undated",
    review.instructor_name,
    review.course_code,
    review.dining_name,
    review.resource_type,
  ]
    .filter(Boolean)
    .join(" \u00b7 ");
}

function ReviewCard({ review, onVote }) {
  const fromRmp = review.source === "rmp";
  return (
    <article className={fromRmp ? styles.rmpCard : styles.card}>
      <h4 className={styles.cardTitle}>
        {review.rating} / 5 &middot; {review.title}
      </h4>
      <p>{review.comment}</p>
      <small>{detailsLine(review)}</small>
      <div>
        {review.tags.map((tag) => (
          <span key={tag} className={styles.tag}>
            {tag}
          </span>
        ))}
      </div>
      {!fromRmp && (
        <div>
          <button
            type="button"
            disabled={review.mine}
            aria-pressed={review.my_vote === 1}
            aria-label="Upvote"
            onClick={() => onVote(review, 1)}
          >
            &#9650; {review.up}
          </button>{" "}
          <button
            type="button"
            disabled={review.mine}
            aria-pressed={review.my_vote === -1}
            aria-label="Downvote"
            onClick={() => onVote(review, -1)}
          >
            &#9660; {review.down}
          </button>
        </div>
      )}
    </article>
  );
}

function Summary({ summary }) {
  if (!summary) return null;
  return (
    <p>
      <strong>{summary.score ?? "No ratings"}</strong> from {summary.count}{" "}
      reviews (app {summary.local_avg ?? "-"}, RateMyProfessors{" "}
      {summary.rmp_avg ?? "-"}
      {summary.rmp_included ? "" : ", not counted"})
      {summary.rmp_difficulty
        ? ` \u00b7 RMP difficulty ${summary.rmp_difficulty}`
        : ""}
    </p>
  );
}

export default function ReviewExplorer({
  kind = "all",
  instructorId = "",
  courseId = "",
  diningId = "",
  resourceType = "",
  tagChoices = [],
}) {
  const [filters, setFilters] = useState(DEFAULT_FILTERS);
  const [options, setOptions] = useState(DEFAULT_OPTIONS);
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [reloads, setReloads] = useState(0);

  const params = useMemo(
    () =>
      buildParams(
        {
          kind,
          instructor_id: instructorId,
          course_id: courseId,
          dining_id: diningId,
          resource_type: resourceType,
        },
        filters,
        options,
      ),
    [kind, instructorId, courseId, diningId, resourceType, filters, options],
  );

  useEffect(() => {
    let active = true;
    const timer = setTimeout(() => {
      fetchReviews(params)
        .then((result) => {
          if (!active) return;
          setData(result);
          setError("");
        })
        .catch((err) => {
          if (active) setError(err.message);
        });
    }, 300);
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [params, reloads]);

  function setFilter(name, value) {
    setFilters((prev) => ({ ...prev, [name]: value }));
  }

  function setOption(name, value) {
    setOptions((prev) => ({ ...prev, [name]: value }));
  }

  function toggleTag(tag) {
    const tags = filters.tags.includes(tag)
      ? filters.tags.filter((item) => item !== tag)
      : [...filters.tags, tag];
    setFilter("tags", tags);
  }

  function handleVote(review, value) {
    const next = review.my_vote === value ? 0 : value;
    castVote(review.review_id, next)
      .then(() => setReloads((count) => count + 1))
      .catch((err) => setError(err.message));
  }

  const allTags = [
    ...new Set([...tagChoices, ...(data ? data.tags_present : [])]),
  ];

  return (
    <section>
      <Summary summary={data?.summary} />
      <div className={styles.controls}>
        <input
          type="search"
          aria-label="Search reviews"
          placeholder='Search reviews ("quotes" for phrases)'
          value={filters.q}
          onChange={(e) => setFilter("q", e.target.value)}
        />
        <select
          aria-label="Sort by"
          value={filters.sort}
          onChange={(e) => setFilter("sort", e.target.value)}
        >
          <option value="date">Date</option>
          <option value="rating">Rating</option>
          <option value="net">Net votes</option>
        </select>
        <select
          aria-label="Sort order"
          value={filters.order}
          onChange={(e) => setFilter("order", e.target.value)}
        >
          <option value="desc">Highest / newest first</option>
          <option value="asc">Lowest / oldest first</option>
        </select>
        <label>
          Min rating{" "}
          <input
            type="number"
            min="1"
            max="5"
            step="0.5"
            value={filters.minRating}
            onChange={(e) => setFilter("minRating", e.target.value)}
          />
        </label>
        <label>
          Since{" "}
          <input
            type="date"
            value={filters.since}
            onChange={(e) => setFilter("since", e.target.value)}
          />
        </label>
        <label>
          Min net votes{" "}
          <input
            type="number"
            value={filters.minNet}
            onChange={(e) => setFilter("minNet", e.target.value)}
          />
        </label>
      </div>
      <div>
        {allTags.map((tag) => (
          <button
            key={tag}
            type="button"
            aria-pressed={filters.tags.includes(tag)}
            className={filters.tags.includes(tag) ? styles.tagOn : styles.tag}
            onClick={() => toggleTag(tag)}
          >
            {tag}
          </button>
        ))}
      </div>
      <fieldset className={styles.options}>
        <legend>Options</legend>
        <label>
          <input
            type="checkbox"
            checked={options.mixRmp}
            onChange={(e) => setOption("mixRmp", e.target.checked)}
          />{" "}
          Mix RateMyProfessors reviews in with app reviews
        </label>
        <label>
          <input
            type="checkbox"
            checked={options.rmpInScore}
            onChange={(e) => setOption("rmpInScore", e.target.checked)}
          />{" "}
          Include RateMyProfessors in the score
        </label>
        <label>
          <input
            type="checkbox"
            checked={options.excludeNegative}
            onChange={(e) => setOption("excludeNegative", e.target.checked)}
          />{" "}
          Exclude negatively rated reviews
        </label>
        <label>
          <input
            type="checkbox"
            checked={options.ageOn}
            onChange={(e) => setOption("ageOn", e.target.checked)}
          />{" "}
          Exclude reviews older than{" "}
          <input
            className={styles.years}
            type="text"
            inputMode="decimal"
            aria-label="Years"
            value={options.ageYears}
            onChange={(e) => setOption("ageYears", e.target.value)}
          />{" "}
          years
        </label>
        <label>
          <input
            type="checkbox"
            checked={options.recentOnly}
            onChange={(e) => setOption("recentOnly", e.target.checked)}
          />{" "}
          Only current and last semester
        </label>
      </fieldset>
      {error && <p role="alert">{error}</p>}
      {data?.rmp_errors.map((message) => (
        <p key={message} role="status">
          {message}
        </p>
      ))}
      <h3>
        {data?.mixed ? "Reviews" : "App reviews"} ({data ? data.total : 0})
      </h3>
      {data?.reviews.map((review) => (
        <ReviewCard key={review.id} review={review} onVote={handleVote} />
      ))}
      {data && !data.mixed && (
        <>
          <h3>RateMyProfessors ({data.rmp_total})</h3>
          {data.rmp_reviews.map((review) => (
            <ReviewCard key={review.id} review={review} onVote={handleVote} />
          ))}
        </>
      )}
    </section>
  );
}
