import { formatSearchCount, searchLines } from "./search.js";
import React, { useMemo, useState, useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  Scan,
  ShieldCheck,
  FileText,
  Upload,
  SlidersHorizontal,
  ArrowRight,
  ArrowLeft,
  FileSpreadsheet,
  ReceiptText,
  ChevronRight,
  ChevronLeft,
  SunMedium,
  LoaderCircle,
  X,
  Download,
  Copy,
  Check,
  Search,
  RectangleHorizontal,
  Undo2,
  FileJson,
  FileDown,
  ChevronDown,
  HardDrive,
} from "lucide-react";
import "./style.css";

const samples = [
  ["invoice", "Invoice", "বাংলা + English", FileSpreadsheet],
  ["receipt", "Receipt", "English", ReceiptText],
  ["form", "Application form", "বাংলা", FileText],
];
function DocumentArt() {
  return (
    <svg
      className="art"
      width="202"
      height="132"
      viewBox="0 0 202 132"
      aria-hidden="true"
    >
      <ellipse cx="101" cy="115" rx="74" ry="7" fill="#dbece4" />
      <g transform="rotate(-12 101 65)">
        <rect
          x="54"
          y="15"
          width="84"
          height="100"
          rx="6"
          fill="#b9ddcf"
          stroke="#478871"
        />
      </g>
      <g transform="rotate(8 101 65)">
        <rect
          x="67"
          y="12"
          width="84"
          height="100"
          rx="5"
          fill="#fffef8"
          stroke="#266d59"
          strokeWidth="1.6"
        />
        <text x="78" y="48" fontSize="29" fontWeight="bold" fill="#16614f">
          অ
        </text>
        <text x="113" y="47" fontSize="20" fontFamily="Georgia" fill="#297360">
          Aa
        </text>
        <path
          d="M80 61h56 M80 71h41 M80 81h56 M80 91h30"
          stroke="#8fb8a8"
          strokeWidth="4"
          strokeLinecap="round"
        />
      </g>
      <path
        d="M44 44v-13h14 M148 31h14v13 M44 86v14h14 M148 100h14V86"
        fill="none"
        stroke="#155d4c"
        strokeWidth="3"
        strokeLinecap="round"
      />
      <path
        d="M31 65H175"
        stroke="#ef774c"
        strokeWidth="3"
        strokeLinecap="round"
      />
      <circle cx="31" cy="65" r="3" fill="#ef774c" />
      <circle cx="175" cy="65" r="3" fill="#ef774c" />
    </svg>
  );
}
function Toggle({ name, info, icon: Icon, on, change }) {
  return (
    <button
      className="toggle"
      role="switch"
      aria-checked={on}
      onClick={() => change(!on)}
    >
      <Icon size={19} />
      <span>
        <strong>{name}</strong>
        <small>{info}</small>
      </span>
      <i />
    </button>
  );
}
function Select({ label, value, onChange, children }) {
  return (
    <label>
      {label}
      <span className="select">
        <select value={value} onChange={(e) => onChange(e.target.value)}>
          {children}
        </select>
        <ChevronDown size={16} />
      </span>
    </label>
  );
}
function download(file, content, type) {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([content], { type }));
  link.download = "BanglaLens." + file;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 2000);
}
function MarkedLine({ hit }) {
  const { t, spans } = hit;
  let cursor = 0;
  const parts = [];
  for (const [start, end] of spans) {
    parts.push(t.slice(cursor, start), <mark key={start}>{t.slice(start, end)}</mark>);
    cursor = end;
  }
  return <>{parts}{t.slice(cursor)}</>;
}

function Review({ result, reset, run, file, boxes }) {
  const [page, setPage] = useState(0),
    [tab, setTab] = useState("Text"),
    [query, setQuery] = useState(""),
    [copied, setCopied] = useState(false);
  const [draw, setDraw] = useState(false),
    [start, setStart] = useState(null),
    [end, setEnd] = useState(null);
  const { pages, pdf, ...metadata } = result,
    p = pages[page];
  const [whole, setWhole] = useState(false);
  const [digits, setDigits] = useState(false);
  const [selection, select] = useState(null);
  const q = query.trim();
  const hits = useMemo(
    () => searchLines(pages, q, { details: true, whole, mode: digits ? "digits" : "nfc" }),
    [pages, q, whole, digits],
  );
  // Never reuse a selection after a redaction rebuild.
  const active = tab === "Text" && !draw &&
    (q ? hits.find((hit) => hit.i === page)
       : selection?.source === result && selection.hit);
  const clean = {
    ...metadata,
    pages: pages.map(({ preview, ...safe }) => safe),
  };
  function pointer(e) {
    const rect = e.currentTarget.getBoundingClientRect();
    const clamp = (n) => Math.max(0, Math.min(n, 1));
    return [
      clamp((e.clientX - rect.left) / rect.width),
      clamp((e.clientY - rect.top) / rect.height),
    ];
  }
  function box(a, b) {
    return {
      page,
      x: Math.min(a[0], b[0]),
      y: Math.min(a[1], b[1]),
      right: Math.max(a[0], b[0]),
      bottom: Math.max(a[1], b[1]),
    };
  }
  const area = start && end && box(start, end);
  function finish(e) {
    if (!start) return;
    const mask = box(start, pointer(e));
    setStart(null);
    setEnd(null);
    if (mask.right - mask.x > 0.002 && mask.bottom - mask.y > 0.002)
      run([...boxes, mask]);
  }
  function move(n, hit = null) {
    select(hit ? { source: result, hit } : null);
    setPage(n);
    setQuery("");
    setStart(null);
    setEnd(null);
  }
  return (
    <>
      <div className="row head">
        <button className="plain" onClick={reset}>
          <ArrowLeft />
          New document
        </button>
        <div className="row exports">
          <button
            onClick={() =>
              download(
                "txt",
                pages.map((i) => i.text).join("\n\n"),
                "text/plain",
              )
            }
          >
            <FileDown />
            Text
          </button>
          <button
            onClick={() =>
              download(
                "json",
                JSON.stringify(clean, null, 2),
                "application/json",
              )
            }
          >
            <FileJson />
            JSON
          </button>
          <button
            className="primary"
            onClick={() =>
              download(
                "pdf",
                Uint8Array.from(atob(pdf), (c) => c.charCodeAt(0)),
                "application/pdf",
              )
            }
          >
            <Download />
            Searchable PDF
          </button>
        </div>
      </div>
      <h1 className="filename">{file.name}</h1>
      <p className="notice">
        <ShieldCheck />
        {result.automatic_redaction
          ? "Automatic masking is on."
          : "Automatic masking is off."}{" "}
        Review every page before sharing. Draw over any missed information.
      </p>
      <div className="review">
        <section className="card">
          <div className="toolbar">
            <div className="row">
              <button
                aria-label="Previous page"
                disabled={!page}
                onClick={() => move(page - 1)}
              >
                <ChevronLeft />
              </button>
              <span>
                {page + 1} / {pages.length}
              </span>
              <button
                aria-label="Next page"
                disabled={page === pages.length - 1}
                onClick={() => move(page + 1)}
              >
                <ChevronRight />
              </button>
            </div>
            <div className="row">
              <button aria-pressed={draw} onClick={() => setDraw(!draw)}>
                <RectangleHorizontal />
                {draw ? "Draw a mask" : "Mask area"}
              </button>
              <button
                disabled={!boxes.length}
                aria-label="Undo last mask"
                onClick={() => {
                  move(boxes.at(-1).page);
                  run(boxes.slice(0, -1));
                }}
              >
                <Undo2 />
              </button>
            </div>
          </div>
          <div className="paper">
            <div
              className={draw ? "preview draw" : "preview"}
              onPointerDown={(e) => {
                if (draw) {
                  e.currentTarget.setPointerCapture(e.pointerId);
                  setStart(pointer(e));
                }
              }}
              onPointerMove={(e) => {
                if (start) setEnd(pointer(e));
              }}
              onPointerCancel={() => {
                setStart(null);
                setEnd(null);
              }}
              onPointerUp={finish}
            >
              <img
                draggable="false"
                src={"data:image/png;base64," + p.preview}
                alt={"Processed page " + (page + 1)}
              />
              {active && active.boxes.map(([x, y, right, bottom], index) => (
                <span className="ocr-hit" key={index} aria-hidden="true"
                  style={{ left: x / p.width * 100 + "%", top: y / p.height * 100 + "%",
                    width: (right - x) / p.width * 100 + "%",
                    height: (bottom - y) / p.height * 100 + "%" }} />
              ))}
              {area && (
                <div
                  className="mask"
                  style={{
                    left: area.x * 100 + "%",
                    top: area.y * 100 + "%",
                    width: (area.right - area.x) * 100 + "%",
                    height: (area.bottom - area.y) * 100 + "%",
                  }}
                />
              )}
            </div>
          </div>
        </section>
        <section className="card extract">
          <div className="stats">
            <strong>{p.type}</strong>
            <span>
              {p.confidence === null
                ? "No score"
                : p.confidence + "% mean confidence"}
            </span>
            <span>{p.masks.length} masked</span>
          </div>
          <div className="row tabs">
            {["Text", "Fields", "Tables"].map((name) => (
              <button
                key={name}
                aria-pressed={tab === name}
                onClick={() => setTab(name)}
              >
                {name}
              </button>
            ))}
          </div>
          {tab === "Text" && (
            <>
              <div className="row search">
                <Search />
                <input
                  aria-label="Search all pages"
                  placeholder="Search all pages"
                  value={query}
                  onChange={(e) => { select(null); setQuery(e.target.value); }}
                />
                {q && (
                  <button
                    aria-label="Clear search"
                    onClick={() => setQuery("")}
                  >
                    <X />
                  </button>
                )}
              </div>
              <div className="search-options">
                <label>
                  <input type="checkbox" checked={whole}
                    onChange={(e) => setWhole(e.target.checked)} />
                  Whole words
                </label>
                <label>
                  <input type="checkbox" checked={digits}
                    onChange={(e) => setDigits(e.target.checked)} />
                  Match ০–৯ and 0–9
                </label>
              </div>
              <p className="search-count" role="status" aria-live="polite">
                {q ? formatSearchCount(hits.length) : ""}
              </p>
              {q ? (
                <div>
                  {hits.map((hit, j) => (
                    <button className="hit" key={j} onClick={() => move(hit.i, hit)}>
                      <span>
                        <small className="match-kind">Page {hit.i + 1} · {hit.label}</small>
                        <MarkedLine hit={hit} />
                      </span>
                    </button>
                  ))}
                </div>
              ) : (
                <>
                  <pre>
                    {active ? p.text.split("\n").map((line, index) => (
                      <React.Fragment key={index}>
                        {index > 0 && "\n"}
                        {index === active.row ? <MarkedLine hit={active} /> : line}
                      </React.Fragment>
                    )) : p.text || "No visible text. Check the language, masks and scan quality."}
                  </pre>
                  {p.text && (
                    <button
                      onClick={async () => {
                        try {
                          await navigator.clipboard.writeText(p.text);
                          setCopied(true);
                          setTimeout(() => setCopied(false), 1600);
                        } catch {
                          download("txt", p.text, "text/plain");
                        }
                      }}
                    >
                      {copied ? <Check /> : <Copy />}
                      {copied ? "Copied" : "Copy page text"}
                    </button>
                  )}
                </>
              )}
            </>
          )}
          {tab === "Fields" && (
            <>
              {Object.keys(p.summary).length > 0 && (
                <>
                  <h3>Summary</h3>
                  {Object.entries(p.summary).map(([key, v]) => (
                    <div className="field" key={key}>
                      <span>{key}</span>
                      <strong>{v}</strong>
                    </div>
                  ))}
                </>
              )}
              <h3>Form fields</h3>
              {p.fields.length
                ? p.fields.map(({ label, value }, i) => (
                    <div className="field" key={i}>
                      <span>{label}</span>
                      <strong>{value}</strong>
                    </div>
                  ))
                : "No labeled fields detected."}
            </>
          )}
          {tab === "Tables" &&
            (p.tables.length
              ? p.tables.map((table, i) => (
                  <div key={i} className="table">
                    <table>
                      <tbody>
                        {table.map((row, j) => (
                          <tr key={j}>
                            {row.map((cell, k) => (
                              <td key={k}>{cell}</td>
                            ))}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ))
              : "No ruled tables detected.")}
        </section>
      </div>
    </>
  );
}

function App() {
  const [caps, setCaps] = useState(null),
    [file, setFile] = useState(null),
    [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  const [engine, setEngine] = useState("tesseract"),
    [language, setLanguage] = useState("ben+eng"),
    [enhance, setEnhance] = useState(false),
    [redact, setRedact] = useState(true);
  const [result, setResult] = useState(null),
    [boxes, setBoxes] = useState([]),
    [over, setOver] = useState(false);
  const picker = useRef();
  useEffect(() => {
    fetch("/api/status")
      .then((r) => r.json())
      .then((c) => {
        setCaps(c);
        if (c.languages.length === 1) setLanguage(c.languages[0]);
      })
      .catch(() =>
        setError("Local service unavailable. Start BanglaLens and reload."),
      );
  }, []);
  function choose(f) {
    setError("");
    setBoxes([]);
    setResult(null);
    setFile(null);
    if (!f) return;
    if (f.size > 12 * 1024 * 1024 || !f.size)
      return setError("Choose a nonempty file up to 12 MiB.");
    if (!/\.(pdf|png|jpe?g|webp)$/i.test(f.name))
      return setError("Choose a PDF, PNG, JPEG or WebP file.");
    setFile(f);
  }
  async function sample(kind) {
    try {
      const r = await fetch("/api/example?kind=" + kind);
      if (!r.ok) throw Error();
      choose(new File([await r.blob()], kind + ".png", { type: "image/png" }));
      setEngine("tesseract");
      setLanguage({ form: "ben", invoice: "ben+eng", receipt: "eng" }[kind]);
    } catch {
      setError(
        "Could not load this example. Check the local service and fonts.",
      );
    }
  }
  async function run(masks = []) {
    setBusy(true);
    setError("");
    try {
      const data = new FormData();
      Object.entries({
        file,
        engine,
        language,
        enhance,
        redact,
        masks: JSON.stringify(masks),
      }).forEach(([k, v]) => data.append(k, v));
      const r = await fetch("/api/analyze", { method: "POST", body: data });
      const value = await r.json();
      if (!r.ok)
        throw Error(
          typeof value.detail === "string"
            ? value.detail
            : "Check document settings.",
        );
      setResult(value);
      setBoxes(masks);
    } catch (e) {
      setError(
        (result ? "Mask update failed. Previous result retained. " : "") +
          e.message,
      );
    } finally {
      setBusy(false);
    }
  }
  const ready =
    caps &&
    (engine !== "tesseract" ||
      language.split("+").every((l) => caps.languages.includes(l)));
  return (
    <>
      <header>
        <div className="wrap row">
          <div className="brand">
            <span>
              <Scan size={36} />
              <b>অ</b>
            </span>
            Bangla<em>Lens</em>
          </div>
          <span className="local">
            <i />
            {caps ? "Local processing" : "Connecting"}
          </span>
        </div>
      </header>
      <main className="wrap">
        {error && (
          <div role="alert">
            {error}
            <button onClick={() => setError("")} aria-label="Dismiss">
              <X />
            </button>
          </div>
        )}
        <fieldset disabled={busy}>
          {result ? (
            <Review
              {...{ file, result, boxes, run }}
              reset={() => choose(null)}
            />
          ) : (
            <>
              <h1>Digitize a document</h1>
              <p>
                Extract searchable text, fields and tables from Bengali and
                English documents.
              </p>
              <div className="workspace">
                <section className="card upload">
                  <input
                    hidden
                    type="file"
                    ref={picker}
                    accept=".pdf,.png,.jpg,.jpeg,.webp"
                    onChange={(e) => {
                      if (e.target.files.length) choose(e.target.files[0]);
                      e.target.value = "";
                    }}
                  />
                  <div
                    className={over ? "drop over" : "drop"}
                    onDragOver={(e) => {
                      e.preventDefault();
                      setOver(true);
                    }}
                    onDragLeave={() => setOver(false)}
                    onDrop={(e) => {
                      e.preventDefault();
                      setOver(false);
                      if (!busy) choose(e.dataTransfer.files[0]);
                    }}
                  >
                    {file ? (
                      <>
                        <FileText size={68} color="#156b55" />
                        <h2>{file.name}</h2>
                        <p>
                          {Math.ceil(file.size / 1024)} KB · Ready to process
                        </p>
                        <div className="row">
                          <button onClick={() => picker.current.click()}>
                            Replace file
                          </button>
                          <button
                            aria-label="Remove file"
                            onClick={() => choose(null)}
                          >
                            <X />
                          </button>
                        </div>
                      </>
                    ) : (
                      <>
                        <DocumentArt />
                        <h2>Drop your document here</h2>
                        <p>PDF, JPG, PNG or WebP · Up to 12 MiB and 5 pages</p>
                        <button
                          className="primary"
                          onClick={() => picker.current.click()}
                        >
                          <Upload />
                          Choose file
                        </button>
                      </>
                    )}
                  </div>
                  <div className="foot">
                    <HardDrive />
                    Files stay on your computer when running locally.
                  </div>
                </section>
                <section className="card settings">
                  <h2>
                    <SlidersHorizontal />
                    Processing settings
                  </h2>
                  <Select
                    label="Recognition"
                    value={engine}
                    onChange={setEngine}
                  >
                    <option value="tesseract">Printed text · Tesseract</option>
                    <option value="paddle" disabled={!caps?.paddle}>
                      PaddleOCR{!caps?.paddle ? " · model required" : ""}
                    </option>
                    <option value="handwriting" disabled={!caps?.handwriting}>
                      Handwritten line
                      {!caps?.handwriting ? " · model required" : ""}
                    </option>
                  </Select>
                  {engine === "tesseract" ? (
                    <Select
                      label="Document language"
                      value={language}
                      onChange={setLanguage}
                    >
                      <option value="ben+eng">Bengali + English</option>
                      <option value="ben">বাংলা · Bengali</option>
                      <option value="eng">English</option>
                    </Select>
                  ) : (
                    <p>
                      {engine === "handwriting"
                        ? "Upload a single cropped line. "
                        : ""}
                      Language depends on your local model.
                    </p>
                  )}
                  <Toggle
                    icon={SunMedium}
                    name="Enhance contrast"
                    info="For dim, faded or tilted scans"
                    on={enhance}
                    change={setEnhance}
                  />
                  <Toggle
                    icon={ShieldCheck}
                    name="Mask sensitive data"
                    info="Hide lines with detected IDs or contacts"
                    on={redact}
                    change={setRedact}
                  />
                  {caps && !ready && (
                    <small>
                      Selected language data missing. Install ben and eng.
                    </small>
                  )}
                  <button
                    className="primary action"
                    disabled={!file || !ready}
                    onClick={() => run()}
                  >
                    Extract document <ArrowRight />
                  </button>
                </section>
              </div>
              <h3 className="try">Try a sample document</h3>
              <div className="samples">
                {samples.map(([id, title, subtitle, Icon]) => (
                  <button key={id} onClick={() => sample(id)}>
                    <span className={id}>
                      <Icon />
                    </span>
                    <span>
                      {title}
                      <small>{subtitle}</small>
                    </span>
                    <ChevronRight />
                  </button>
                ))}
              </div>
            </>
          )}
        </fieldset>
        {busy && (
          <div className="busy" role="status">
            <LoaderCircle />
            {result ? "Rebuilding exports…" : "Reading document…"}
          </div>
        )}
      </main>
    </>
  );
}
createRoot(document.getElementById("root")).render(<App />);
