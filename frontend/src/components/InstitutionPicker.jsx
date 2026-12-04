import { useEffect, useState } from "react";
import { apiFetch } from "../api";

// the backend accepts at most 20 of each; keep the form well below that
const MAX_ROWS = 10;

export default function InstitutionPicker({ onChange }) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState([]);
  const [selected, setSelected] = useState(null);
  const [error, setError] = useState("");
  // one text value per input: the first major is always there, the + buttons add more
  const [majorRows, setMajorRows] = useState([""]);
  const [minorRows, setMinorRows] = useState([]);

  useEffect(() => {
    if (query.trim().length < 2 || selected) {
      return;
    }

    const controller = new AbortController();

    const timer = setTimeout(async () => {
      try {
        const response = await apiFetch(
          `/institutions?q=${encodeURIComponent(query)}`,
          { signal: controller.signal },
        );
        const data = await response.json();

        if (!controller.signal.aborted) {
          setResults(data);
          setError("");
        }
      } catch (err) {
        if (!controller.signal.aborted) {
          setError(err.message);
        }
      }
    }, 300);

    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [query, selected]);

  function programValue(school, text) {
    return school?.programs.find((item) => item.label === text)?.value;
  }

  // tell the sign up form what to send: valid, unique majors and non-empty minors
  function publish(school, majorTexts, minorTexts) {
    if (!school) {
      onChange(null);
      return;
    }

    const majors = [];
    for (const text of majorTexts) {
      const value = programValue(school, text);

      if (value && !majors.includes(value)) {
        majors.push(value);
      }
    }

    const minors = [];
    for (const text of minorTexts) {
      const minor = text.trim();

      if (
        minor &&
        !minors.some((other) => other.toLowerCase() === minor.toLowerCase())
      ) {
        minors.push(minor);
      }
    }

    onChange({ scorecard_id: school.id, majors, minors });
  }

  function changeMajors(next) {
    setMajorRows(next);
    publish(selected, next, minorRows);
  }

  function changeMinors(next) {
    setMinorRows(next);
    publish(selected, majorRows, next);
  }

  function majorError(index) {
    const text = majorRows[index];

    if (!text) {
      return "";
    }

    if (!programValue(selected, text)) {
      return "Select a major from the options.";
    }

    return majorRows.indexOf(text) === index
      ? ""
      : "This major is already added.";
  }

  function minorError(index) {
    const text = minorRows[index].trim().toLowerCase();

    if (!text) {
      return "";
    }

    const first = minorRows.findIndex(
      (other) => other.trim().toLowerCase() === text,
    );

    return first === index ? "" : "This minor is already added.";
  }

  async function choose(id) {
    try {
      const response = await apiFetch(`/institutions/${id}`);
      const data = await response.json();

      setSelected(data);
      setQuery(data.name);
      setResults([]);
      setMajorRows([""]);
      setMinorRows([]);
      publish(data, [""], []);
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <fieldset>
      <legend>Institution and Majors/Minors</legend>

      <label>
        US institution
        <input
          value={query}
          required
          onChange={(event) => {
            setQuery(event.target.value);
            setSelected(null);
            setResults([]);
            setMajorRows([""]);
            setMinorRows([]);
            onChange(null);
          }}
        />
      </label>

      {error && <p role="alert">{error}</p>}

      {results.map((school) => (
        <button key={school.id} type="button" onClick={() => choose(school.id)}>
          <span>
            {school.name}
            {school.acronym ? ` (${school.acronym})` : ""}
            {" \u2014 "}
            {school.city}, {school.state}
          </span>

          {school.native_name && school.native_name !== school.name && (
            <small style={{ display: "block" }}>{school.native_name}</small>
          )}

          {school.aliases?.length > 0 && (
            <small style={{ display: "block" }}>
              Also known as: {school.aliases.slice(0, 3).join("; ")}
            </small>
          )}
        </button>
      ))}

      {selected?.native_name && selected.native_name !== selected.name && (
        <p>{selected.native_name}</p>
      )}

      {selected && (
        <>
          {majorRows.map((text, index) => (
            <div key={index}>
              <label>
                {index === 0 ? "Major / program" : `Additional major ${index}`}
                <input
                  list="institution-programs"
                  value={text}
                  placeholder={
                    index === 0 ? "Undeclared / not listed" : "Another major"
                  }
                  ref={(node) => node?.setCustomValidity(majorError(index))}
                  onChange={(event) =>
                    changeMajors(
                      majorRows.map((row, i) =>
                        i === index ? event.target.value : row,
                      ),
                    )
                  }
                />
              </label>

              {index > 0 && (
                <button
                  type="button"
                  aria-label={`Remove additional major ${index}`}
                  onClick={() =>
                    changeMajors(majorRows.filter((_, i) => i !== index))
                  }
                >
                  &times;
                </button>
              )}

              {majorError(index) && (
                <small role="alert">{majorError(index)}</small>
              )}
            </div>
          ))}

          <datalist id="institution-programs">
            {selected.programs.map((item) => (
              <option key={item.value} value={item.label} />
            ))}
          </datalist>

          <button
            type="button"
            onClick={() => changeMajors([...majorRows, ""])}
            disabled={majorRows.length >= MAX_ROWS}
          >
            <span aria-hidden="true">+</span> Add another major
          </button>

          {minorRows.map((text, index) => (
            <div key={index}>
              <label>
                Minor {index + 1}
                <input
                  value={text}
                  maxLength={100}
                  placeholder="Minor"
                  ref={(node) => node?.setCustomValidity(minorError(index))}
                  onChange={(event) =>
                    changeMinors(
                      minorRows.map((row, i) =>
                        i === index ? event.target.value : row,
                      ),
                    )
                  }
                />
              </label>

              <button
                type="button"
                aria-label={`Remove minor ${index + 1}`}
                onClick={() =>
                  changeMinors(minorRows.filter((_, i) => i !== index))
                }
              >
                &times;
              </button>

              {minorError(index) && (
                <small role="alert">{minorError(index)}</small>
              )}
            </div>
          ))}

          <button
            type="button"
            onClick={() => changeMinors([...minorRows, ""])}
            disabled={minorRows.length >= MAX_ROWS}
          >
            <span aria-hidden="true">+</span> Add a minor
          </button>
        </>
      )}
    </fieldset>
  );
}
