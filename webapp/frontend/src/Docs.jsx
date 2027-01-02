// Music Generator — Copyright (c) 2026 Galen Spikes. MIT License.
// https://github.com/galenspikes/music-generator
import React, { useEffect, useMemo, useState } from "react";
import { marked } from "marked";
import { fetchDoc, fetchDocs, fetchRecipes } from "@shared/backend.js";
import { AS_TYPED } from "./util.js";

// The docs someone in the instrument wants, as /api/docs lists them, opening on the
// first (the tutorial). The chord recipes are one of them, shown as a browser to search
// instead of a table: + insert puts a recipe in the chart. A link to a doc the list
// leaves out opens here too; the rest of the docs is on the docs site.
const RECIPES = "reference/chord-recipes";

export default function Docs({ spec, isSong, setField, setTab }) {
  const [sections, setSections] = useState([]);
  const [slug, setSlug] = useState(null); // the first listed, once the list is in
  const [page, setPage] = useState({ slug: null, text: "" }); // the doc last loaded
  const [recipes, setRecipes] = useState([]);
  const [search, setSearch] = useState("");
  const [failed, setFailed] = useState(""); // the docs list or the recipes didn't load

  useEffect(() => {
    const fail = (what) => (err) => setFailed((f) => f || `Couldn't load ${what}: ${err.message}`);
    fetchDocs().then((list) => {
      setSections(list);
      setSlug((s) => s || list[0]?.docs[0]?.slug || null);
    }).catch(fail("the docs"));
    fetchRecipes().then(setRecipes).catch(fail("the chord recipes"));
  }, []);

  useEffect(() => {
    if (!slug || slug === RECIPES) return undefined;
    let stale = false;
    fetchDoc(slug)
      .then((text) => !stale && setPage({ slug, text }))
      .catch((err) => !stale && setPage({ slug, text: `*Couldn't load this page: ${err.message}*` }));
    return () => { stale = true; };
  }, [slug]);

  // A picture beside a doc (docs/tutorials/pictures/…) isn't in the engine's bundle: it's
  // published with the docs site, at /docs/ beside /app/. Until the doc asked for is
  // in, nothing shows: the last one's pictures would be looked for beside this one.
  const html = useMemo(() => {
    if (!slug || page.slug !== slug) return "";
    const dir = slug.split("/").slice(0, -1).join("/");
    return marked.parse(page.text).replace(/<img src="(?![a-z]+:|\/)([^"]+)"/g,
      (_, src) => `<img src="../docs/${dir ? `${dir}/` : ""}${src}"`);
  }, [page, slug]);

  // Cross-links between docs (relative .md links, possibly with ../ or a
  // subdir) resolve against the current doc's directory and open that doc here,
  // listed or not, instead of navigating away.
  const handleDocClick = (e) => {
    const a = e.target.closest("a");
    if (!a) return;
    const href = a.getAttribute("href") || "";
    if (!/\.md($|[?#])/.test(href) || /^https?:\/\//.test(href)) return;
    const clean = href.replace(/[?#].*$/, "").replace(/\.md$/, "");
    // Resolve `clean` relative to the current slug's directory.
    const baseParts = slug.split("/").slice(0, -1);
    for (const part of clean.split("/")) {
      if (part === "." || part === "") continue;
      if (part === "..") baseParts.pop();
      else baseParts.push(part);
    }
    e.preventDefault();
    setSlug(baseParts.join("/"));
  };

  const grouped = useMemo(() => {
    const q = search.trim().toLowerCase();
    const filtered = q
      ? recipes.filter(
          (r) =>
            r.name.toLowerCase().includes(q) ||
            r.description.toLowerCase().includes(q) ||
            r.category.toLowerCase().includes(q)
        )
      : recipes;
    const by = {};
    for (const r of filtered) (by[r.category] ||= []).push(r);
    return Object.entries(by);
  }, [recipes, search]);

  const insertRecipe = (name) => {
    const cur = (spec.keys || "").trim();
    const token = `C::${name}`;
    setField("keys")(cur ? `${cur}, ${token}` : token);
    setTab("editor");
  };

  return (
    <section className="docs-page">
      <nav className="docs-nav">
        {sections.map((s) => (
          <div className="docs-navsection" key={s.section}>
            <div className="docs-navsection-label">{s.section}</div>
            {s.docs.map((d) => (
              <button key={d.slug} className={"docs-navitem" + (slug === d.slug ? " on" : "")}
                onClick={() => setSlug(d.slug)}>{d.title}</button>
            ))}
          </div>
        ))}
        <a className="docs-all" href="../docs/" target="_blank" rel="noreferrer"
          title="The command line, how it's built and the decisions behind it">All the docs ↗</a>
      </nav>
      <div className="docs-body">
        {failed && <div className="docs-failed" role="alert">⚠ {failed}</div>}
        {slug === RECIPES ? (
          <div className="recipes-browser">
            <input {...AS_TYPED}
              className="textfield mono recipes-search"
              placeholder="search recipes…"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
            <a className="recipes-deeplink" href="../chords.html"
              target="_blank" rel="noreferrer">
              Full pitch-class analysis — notes, prime form, Forte number, consonance ↗
            </a>
            {grouped.map(([cat, items]) => (
              <div className="recipes-group" key={cat}>
                <div className="recipes-group-label">{cat}</div>
                <div className="recipes-grid">
                  {items.map((r) => (
                    <div className="recipe-card" key={r.name}>
                      <div className="recipe-card-head">
                        <code className="recipe-name">{r.name}</code>
                        <button className="recipe-insert" disabled={isSong}
                          title={isSong ? "A song has its own chords. Press + New to start a groove." : undefined}
                          onClick={() => insertRecipe(r.name)}>+ insert</button>
                      </div>
                      {r.description && <div className="recipe-desc">{r.description}</div>}
                      <div className="recipe-meta">
                        <span className="recipe-intervals">{r.intervals.join(", ")}</span>
                        <span className="recipe-notes">{r.notes.join(" ")}</span>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            ))}
            {recipes.length > 0 && grouped.length === 0 && (
              <div className="recipes-empty">no recipes match "{search}"</div>
            )}
          </div>
        ) : (
          <div className="doc-md" onClick={handleDocClick} dangerouslySetInnerHTML={{ __html: html }} />
        )}
      </div>
    </section>
  );
}
