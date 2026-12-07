import { useEffect, useState } from "react";
import {
  compareProfessors,
  fetchCourseInstructors,
  fetchInstructorAverages,
  fetchReviewOptions,
  getProfessors,
  searchReviewTargets,
} from "../api";
import NavBar from "../components/NavBar";
import ReviewExplorer from "../components/ReviewExplorer";
import styles from "./Reviews.module.css";

const TABS = [
  {
    id: "professors",
    label: "Professors",
    placeholder: "Search professor name",
    tagGroup: "educational",
  },
  {
    id: "courses",
    label: "Courses",
    placeholder: "Search course code or name",
    tagGroup: "educational",
  },
  {
    id: "dining",
    label: "Dining",
    placeholder: "Search dining location",
    tagGroup: "dining",
  },
  {
    id: "resources",
    label: "Resources",
    placeholder: "Search resource type",
    tagGroup: "resource",
  },
];

const STAT_ROWS = [
  ["Overall", "score"],
  ["App average", "local_avg"],
  ["RateMyProfessors average", "rmp_avg"],
  ["RMP difficulty", "rmp_difficulty"],
  ["Last 2 years", "recent_avg"],
  ["Reviews counted", "count"],
];

// turns a search result into a list of buttons, each with the props the
// review explorer needs for that thing
function targetItems(tab, found) {
  if (tab === "courses") {
    return found.courses.map((course) => ({
      key: course.course_id,
      label: `${course.code} ${course.course_name}`,
      scope: { kind: "educational", courseId: course.course_id },
    }));
  }
  if (tab === "dining") {
    return found.dining.map((place) => ({
      key: place.dining_id,
      label: place.dining_name,
      scope: { kind: "dining", diningId: place.dining_id },
    }));
  }
  return found.resource_types.map((type) => ({
    key: type,
    label: type,
    scope: { kind: "resource", resourceType: type },
  }));
}

function ProfessorList({ professors, averages, search, onOpen }) {
  const text = search.toLowerCase();
  const matches = professors.filter((p) =>
    `${p.professor_name} ${p.professor_department}`
      .toLowerCase()
      .includes(text),
  );
  if (matches.length === 0) {
    return <p className={styles.empty}>No professors found.</p>;
  }
  return matches.map((p) => {
    const rating = averages[p.professor_id];
    return (
      <div
        key={p.professor_id}
        className={styles.professorCard}
        onClick={() => onOpen(p.professor_id)}
      >
        <div className={styles.score}>{rating ? rating.average : "NA"}</div>
        <div className={styles.professorInfo}>
          <h3 className={styles.professorName}>{p.professor_name}</h3>
          <p className={styles.professorMeta}>{p.professor_department}</p>
          <p className={styles.professorMeta}>
            {rating ? `${rating.count} ratings` : "No ratings yet"}
          </p>
        </div>
        <button type="button" className={styles.primaryButton}>
          View
        </button>
      </div>
    );
  });
}

function TargetList({ tab, found, onPick }) {
  if (!found) return null;
  const items = targetItems(tab, found);
  if (items.length === 0) return <p className={styles.empty}>Nothing found.</p>;
  return (
    <ul className={styles.targets}>
      {items.map((item) => (
        <li key={item.key}>
          <button
            type="button"
            className={styles.target}
            onClick={() => onPick(item)}
          >
            {item.label}
          </button>
        </li>
      ))}
    </ul>
  );
}

function CompareProfessors({ courseId }) {
  const [instructors, setInstructors] = useState([]);
  const [picked, setPicked] = useState([]);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    fetchCourseInstructors(courseId)
      .then(setInstructors)
      .catch((err) => setError(err.message));
  }, [courseId]);

  function toggle(id) {
    setPicked((prev) =>
      prev.includes(id)
        ? prev.filter((item) => item !== id)
        : [...prev, id].slice(0, 4),
    );
  }

  function runCompare() {
    compareProfessors(picked, courseId)
      .then(setResult)
      .catch((err) => setError(err.message));
  }

  if (instructors.length < 2) return null;
  return (
    <fieldset className={styles.compare}>
      <legend>Compare professors for this course (pick 2 to 4)</legend>
      {instructors.map((person) => (
        <label key={person.instructor_id}>
          <input
            type="checkbox"
            checked={picked.includes(person.instructor_id)}
            onChange={() => toggle(person.instructor_id)}
          />{" "}
          {person.name}{" "}
        </label>
      ))}
      <button type="button" disabled={picked.length < 2} onClick={runCompare}>
        Compare
      </button>
      {error && <p role="alert">{error}</p>}
      {result && (
        <table className={styles.compareTable}>
          <thead>
            <tr>
              <th scope="col">Stat</th>
              {result.professors.map((p) => (
                <th key={p.instructor_id} scope="col">
                  {p.name}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {STAT_ROWS.map(([label, key]) => (
              <tr key={key}>
                <th scope="row">{label}</th>
                {result.professors.map((p) => (
                  <td key={p.instructor_id}>{p.summary[key] ?? "-"}</td>
                ))}
              </tr>
            ))}
            <tr>
              <th scope="row">Top tags</th>
              {result.professors.map((p) => (
                <td key={p.instructor_id}>
                  {p.summary.top_tags
                    .map(([tag, n]) => `${tag} (${n})`)
                    .join(", ") || "-"}
                </td>
              ))}
            </tr>
          </tbody>
        </table>
      )}
    </fieldset>
  );
}

export default function Reviews({ goTo, openProfessor }) {
  const [tab, setTab] = useState("professors");
  const [search, setSearch] = useState("");
  const [professors, setProfessors] = useState([]);
  const [averages, setAverages] = useState({});
  const [tagOptions, setTagOptions] = useState({});
  const [found, setFound] = useState(null);
  const [selected, setSelected] = useState(null);

  useEffect(() => {
    getProfessors().then(setProfessors);
    fetchInstructorAverages()
      .then(setAverages)
      .catch(() => setAverages({}));
    fetchReviewOptions()
      .then((data) => setTagOptions(data.tags))
      .catch(() => setTagOptions({}));
  }, []);

  useEffect(() => {
    if (tab === "professors") return undefined;
    const timer = setTimeout(() => {
      searchReviewTargets(search)
        .then(setFound)
        .catch(() => setFound(null));
    }, 250);
    return () => clearTimeout(timer);
  }, [tab, search]);

  function changeTab(id) {
    setTab(id);
    setSearch("");
    setSelected(null);
  }

  const current = TABS.find((item) => item.id === tab);

  return (
    <div className={styles.page}>
      <NavBar goTo={goTo} />
      <div className={styles.banner}>
        <h1 className={styles.bannerTitle}>Reviews</h1>
        <p className={styles.bannerText}>
          Search professors, courses, dining and campus resources.
        </p>
      </div>
      <div className={styles.content}>
        <div role="tablist" className={styles.tabs}>
          {TABS.map((item) => (
            <button
              key={item.id}
              type="button"
              role="tab"
              aria-selected={tab === item.id}
              className={tab === item.id ? styles.tabActive : styles.tab}
              onClick={() => changeTab(item.id)}
            >
              {item.label}
            </button>
          ))}
        </div>
        {selected ? (
          <div>
            <button
              type="button"
              className={styles.linkButton}
              onClick={() => setSelected(null)}
            >
              Back to search
            </button>
            <h2>{selected.label}</h2>
            {selected.scope.courseId && (
              <CompareProfessors courseId={selected.scope.courseId} />
            )}
            <ReviewExplorer
              key={selected.key}
              {...selected.scope}
              tagChoices={tagOptions[current.tagGroup] ?? []}
            />
          </div>
        ) : (
          <>
            <input
              className={styles.search}
              placeholder={current.placeholder}
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
            {tab === "professors" ? (
              <ProfessorList
                professors={professors}
                averages={averages}
                search={search}
                onOpen={openProfessor}
              />
            ) : (
              <TargetList tab={tab} found={found} onPick={setSelected} />
            )}
          </>
        )}
      </div>
    </div>
  );
}
