import React, { useEffect, useMemo, useState } from 'react';

import {
    fetchBibleBooks,
    fetchBibleChapter,
    fetchCommentaryForVerse,
    fetchSourceParagraphsAfter,
    fetchSourceParagraphsBefore,
    fetchSourceParagraphWindow,
} from './api';
import type {
    BibleBook,
    BibleVerse,
    CommentaryResult,
    SourceParagraph,
    SourceReference,
} from './types';

function clamp(n: number, min: number, max: number): number {
    return Math.max(min, Math.min(max, n));
}

const DEFAULT_BOOK = 'John';
const DEFAULT_CHAPTER = 3;

type ViewMode = 'reader' | 'source';

interface UrlState {
    book: string;
    chapter: number;
    verse: number | null;
    view: ViewMode;
    doc: string | null;
    para: string | null;
}

function readUrlState(search: string): UrlState {
    const params = new URLSearchParams(search);
    const book = params.get('book')?.trim() || DEFAULT_BOOK;

    const rawChapter = Number.parseInt(params.get('chapter') || '', 10);
    const chapter = Number.isFinite(rawChapter) && rawChapter >= 1 ? rawChapter : DEFAULT_CHAPTER;

    const rawVerse = Number.parseInt(params.get('verse') || '', 10);
    const verse = Number.isFinite(rawVerse) && rawVerse >= 1 ? rawVerse : null;

    const rawView = params.get('view');
    const view: ViewMode = rawView === 'source' ? 'source' : 'reader';
    const doc = params.get('doc')?.trim() || null;
    const para = params.get('para')?.trim() || null;

    if (view === 'source' && (!doc || !para)) {
        return { book, chapter, verse, view: 'reader', doc: null, para: null };
    }

    return { book, chapter, verse, view, doc, para };
}

function buildUrl(state: UrlState): string {
    const params = new URLSearchParams();
    params.set('book', state.book);
    params.set('chapter', String(state.chapter));

    if (state.verse != null) {
        params.set('verse', String(state.verse));
    }

    if (state.view === 'source' && state.doc && state.para) {
        params.set('view', 'source');
        params.set('doc', state.doc);
        params.set('para', state.para);
    }

    const query = params.toString();
    return `${window.location.pathname}${query ? `?${query}` : ''}${window.location.hash}`;
}

function parseOsisStart(osis: string): { book: string; chapter: number; verse: number } | null {
    const parts = osis.split('.');
    if (parts.length !== 3) return null;

    const book = parts[0] ?? '';
    const chapterPart = parts[1] ?? '';
    const versePart = parts[2] ?? '';
    if (!book) return null;

    const chapter = Number.parseInt(chapterPart, 10);
    const verse = Number.parseInt(versePart, 10);
    if (!Number.isFinite(chapter) || !Number.isFinite(verse) || chapter < 1 || verse < 1) return null;

    return {
        book,
        chapter,
        verse,
    };
}

function mergeUniqueByParagraphId(current: SourceParagraph[], incoming: SourceParagraph[]): SourceParagraph[] {
    const seen = new Set(current.map((row) => row.paragraph_id));
    const toAdd = incoming.filter((row) => !seen.has(row.paragraph_id));
    return [...current, ...toAdd];
}

export default function App(): React.ReactElement {
    const initialUrl = useMemo(() => readUrlState(window.location.search), []);

    const [books, setBooks] = useState<BibleBook[]>([]);
    const [book, setBook] = useState<string>(initialUrl.book);
    const [chapter, setChapter] = useState<number>(initialUrl.chapter);
    const [chapterInput, setChapterInput] = useState<string>(String(initialUrl.chapter));
    const [verses, setVerses] = useState<BibleVerse[]>([]);
    const [loading, setLoading] = useState<boolean>(true);
    const [error, setError] = useState<string | null>(null);

    const [selectedVerse, setSelectedVerse] = useState<number | null>(initialUrl.verse);
    const [commentary, setCommentary] = useState<CommentaryResult[]>([]);
    const [commentaryLoading, setCommentaryLoading] = useState<boolean>(false);
    const [commentaryError, setCommentaryError] = useState<string | null>(null);

    const [view, setView] = useState<ViewMode>(initialUrl.view);
    const [sourceDocId, setSourceDocId] = useState<string | null>(initialUrl.doc);
    const [sourceAnchor, setSourceAnchor] = useState<string | null>(initialUrl.para);
    const [sourceIncludeNonBody, setSourceIncludeNonBody] = useState<boolean>(false);
    const [sourceParagraphs, setSourceParagraphs] = useState<SourceParagraph[]>([]);
    const [sourceMeta, setSourceMeta] = useState<Record<string, unknown>>({});
    const [sourceLoading, setSourceLoading] = useState<boolean>(false);
    const [sourceError, setSourceError] = useState<string | null>(null);
    const [sourceHasPrev, setSourceHasPrev] = useState<boolean>(false);
    const [sourceHasNext, setSourceHasNext] = useState<boolean>(false);
    const [sourcePaging, setSourcePaging] = useState<'before' | 'after' | null>(null);

    const currentBookMeta = useMemo(() => books.find((b) => b.osis === book) ?? null, [books, book]);
    const maxChapter = currentBookMeta?.chapters ?? 1;

    useEffect(() => {
        const onPopState = (): void => {
            const state = readUrlState(window.location.search);
            setBook(state.book);
            setChapter(state.chapter);
            setChapterInput(String(state.chapter));
            setSelectedVerse(state.verse);
            setView(state.view);
            setSourceDocId(state.doc);
            setSourceAnchor(state.para);
        };

        window.addEventListener('popstate', onPopState);
        return () => window.removeEventListener('popstate', onPopState);
    }, []);

    useEffect(() => {
        const nextUrl = buildUrl({
            book,
            chapter,
            verse: selectedVerse,
            view,
            doc: sourceDocId,
            para: sourceAnchor,
        });
        if (`${window.location.pathname}${window.location.search}${window.location.hash}` !== nextUrl) {
            window.history.replaceState(null, '', nextUrl);
        }
    }, [book, chapter, selectedVerse, view, sourceDocId, sourceAnchor]);

    useEffect(() => {
        let cancelled = false;
        setError(null);
        setLoading(true);

        (async () => {
            try {
                const booksRes = await fetchBibleBooks();
                if (cancelled) return;
                setBooks(booksRes.books);
            } catch (e) {
                if (!cancelled) setError(e instanceof Error ? e.message : String(e));
            } finally {
                if (!cancelled) setLoading(false);
            }
        })();

        return () => {
            cancelled = true;
        };
    }, []);

    useEffect(() => {
        if (books.length === 0) return;

        const fallbackBook = books[0]?.osis ?? DEFAULT_BOOK;
        const nextBook = books.some((b) => b.osis === book) ? book : fallbackBook;
        const nextBookMeta = books.find((b) => b.osis === nextBook) ?? null;
        const nextMaxChapter = nextBookMeta?.chapters ?? 1;
        const nextChapter = clamp(chapter, 1, nextMaxChapter);

        if (nextBook !== book) {
            setBook(nextBook);
        }
        if (nextChapter !== chapter) {
            setChapter(nextChapter);
            setChapterInput(String(nextChapter));
        }
    }, [books, book, chapter]);

    useEffect(() => {
        if (!currentBookMeta) return;
        if (chapter < 1) {
            setChapter(1);
            return;
        }
        if (chapter > maxChapter) {
            setChapter(maxChapter);
        }
    }, [chapter, currentBookMeta, maxChapter]);

    useEffect(() => {
        setChapterInput(String(chapter));
    }, [chapter]);

    useEffect(() => {
        let cancelled = false;
        setError(null);
        setVerses([]);

        (async () => {
            try {
                const chapterRes = await fetchBibleChapter(book, chapter);
                if (cancelled) return;
                setVerses(chapterRes.verses);

                if (selectedVerse != null && !chapterRes.verses.some((v) => v.verse === selectedVerse)) {
                    setSelectedVerse(null);
                }
                setCommentary([]);
                setCommentaryError(null);
            } catch (e) {
                if (!cancelled) setError(e instanceof Error ? e.message : String(e));
            }
        })();

        return () => {
            cancelled = true;
        };
    }, [book, chapter]);

    useEffect(() => {
        if (selectedVerse == null || view !== 'reader') return;

        let cancelled = false;
        setCommentaryLoading(true);
        setCommentaryError(null);
        setCommentary([]);

        (async () => {
            try {
                const response = await fetchCommentaryForVerse(book, chapter, selectedVerse);
                if (cancelled) return;
                setCommentary(response.results);
            } catch (e) {
                if (!cancelled) {
                    setCommentaryError(e instanceof Error ? e.message : String(e));
                }
            } finally {
                if (!cancelled) setCommentaryLoading(false);
            }
        })();

        return () => {
            cancelled = true;
        };
    }, [book, chapter, selectedVerse, view]);

    useEffect(() => {
        if (view !== 'source') return;
        if (!sourceDocId || !sourceAnchor) {
            setSourceError('Missing source document or paragraph anchor.');
            setSourceParagraphs([]);
            return;
        }

        let cancelled = false;
        setSourceLoading(true);
        setSourceError(null);
        setSourceParagraphs([]);

        (async () => {
            try {
                const payload = await fetchSourceParagraphWindow(
                    sourceDocId,
                    sourceAnchor,
                    20,
                    20,
                    sourceIncludeNonBody,
                );
                if (cancelled) return;
                setSourceMeta(payload.source as Record<string, unknown>);
                setSourceParagraphs(payload.paragraphs);
                setSourceHasPrev(payload.has_prev);
                setSourceHasNext(payload.has_next);
            } catch (e) {
                if (!cancelled) {
                    setSourceError(e instanceof Error ? e.message : String(e));
                }
            } finally {
                if (!cancelled) setSourceLoading(false);
            }
        })();

        return () => {
            cancelled = true;
        };
    }, [view, sourceDocId, sourceAnchor, sourceIncludeNonBody]);

    function pushUrlState(next: UrlState): void {
        window.history.pushState(null, '', buildUrl(next));
        setBook(next.book);
        setChapter(next.chapter);
        setChapterInput(String(next.chapter));
        setSelectedVerse(next.verse);
        setView(next.view);
        setSourceDocId(next.doc);
        setSourceAnchor(next.para);
    }

    function applyChapterInput(): void {
        if (!currentBookMeta) return;

        const parsed = Number.parseInt(chapterInput, 10);
        if (Number.isNaN(parsed)) {
            setChapterInput(String(chapter));
            return;
        }

        const nextChapter = clamp(parsed, 1, maxChapter);
        setChapter(nextChapter);
        setChapterInput(String(nextChapter));
    }

    async function loadEarlierParagraphs(): Promise<void> {
        if (!sourceDocId || sourceParagraphs.length === 0 || sourcePaging != null) return;
        const firstParagraph = sourceParagraphs[0];
        if (!firstParagraph) return;
        const cursor = firstParagraph.paragraph_id;
        setSourcePaging('before');
        try {
            const payload = await fetchSourceParagraphsBefore(
                sourceDocId,
                cursor,
                20,
                sourceIncludeNonBody,
            );
            setSourceParagraphs((current) => {
                const merged = mergeUniqueByParagraphId(payload.paragraphs, current);
                return merged;
            });
            setSourceHasPrev(payload.has_prev);
        } catch (e) {
            setSourceError(e instanceof Error ? e.message : String(e));
        } finally {
            setSourcePaging(null);
        }
    }

    async function loadLaterParagraphs(): Promise<void> {
        if (!sourceDocId || sourceParagraphs.length === 0 || sourcePaging != null) return;
        const lastParagraph = sourceParagraphs[sourceParagraphs.length - 1];
        if (!lastParagraph) return;
        const cursor = lastParagraph.paragraph_id;
        setSourcePaging('after');
        try {
            const payload = await fetchSourceParagraphsAfter(
                sourceDocId,
                cursor,
                20,
                sourceIncludeNonBody,
            );
            setSourceParagraphs((current) => mergeUniqueByParagraphId(current, payload.paragraphs));
            setSourceHasNext(payload.has_next);
        } catch (e) {
            setSourceError(e instanceof Error ? e.message : String(e));
        } finally {
            setSourcePaging(null);
        }
    }

    function openSourceViewer(item: CommentaryResult): void {
        const next: UrlState = {
            book,
            chapter,
            verse: selectedVerse,
            view: 'source',
            doc: item.doc_id,
            para: item.paragraph_id,
        };
        pushUrlState(next);
        setSourceIncludeNonBody(false);
    }

    function backToReader(): void {
        pushUrlState({
            book,
            chapter,
            verse: selectedVerse,
            view: 'reader',
            doc: null,
            para: null,
        });
    }

    function onReferenceClick(ref: SourceReference): void {
        const parsed = parseOsisStart(ref.start_osis);
        if (!parsed) return;

        pushUrlState({
            book: parsed.book,
            chapter: parsed.chapter,
            verse: parsed.verse,
            view: 'reader',
            doc: null,
            para: null,
        });
    }

    function renderParagraphText(text: string, refs: SourceReference[]): React.ReactNode {
        if (refs.length === 0) return text;

        const ordered = [...refs].sort((a, b) => a.start_index - b.start_index);
        const chunks: React.ReactNode[] = [];
        let cursor = 0;

        for (const ref of ordered) {
            const start = Math.max(0, ref.start_index);
            const end = Math.min(text.length, ref.end_index);
            if (start >= end || start < cursor) {
                continue;
            }

            if (start > cursor) {
                chunks.push(text.slice(cursor, start));
            }

            const refText = text.slice(start, end);
            chunks.push(
                <button
                    key={`${ref.ref_id}:${start}:${end}`}
                    type="button"
                    className="source-ref"
                    onClick={() => onReferenceClick(ref)}
                    title={`${ref.start_osis} -> ${ref.end_osis}`}
                >
                    {refText}
                </button>,
            );
            cursor = end;
        }

        if (cursor < text.length) {
            chunks.push(text.slice(cursor));
        }
        return chunks;
    }

    if (view === 'source') {
        const commentator = (sourceMeta.commentator as { name?: string; title?: string } | undefined) ?? {};
        const sourceName = String(sourceMeta.source_name ?? 'Unknown source');

        return (
            <div className="app app--source">
                <header className="topbar">
                    <div className="brand">
                        <div className="brand__title">{sourceName}</div>
                        <div className="brand__subtitle">
                            {commentator.name ? `${commentator.name} (${commentator.title ?? 'commentator'})` : ''}
                        </div>
                    </div>

                    <div className="controls">
                        <label className="field field--inline">
                            <input
                                type="checkbox"
                                checked={sourceIncludeNonBody}
                                onChange={(e) => setSourceIncludeNonBody(e.target.checked)}
                            />
                            <span>Show headers/footers</span>
                        </label>

                        <button type="button" className="back-btn" onClick={backToReader}>
                            Back To Reader
                        </button>
                    </div>
                </header>

                <main className="source-page">
                    {sourceError ? <div className="notice notice--error">{sourceError}</div> : null}
                    {sourceLoading ? <div className="placeholder">Loading source...</div> : null}

                    {!sourceLoading && sourceHasPrev ? (
                        <div className="source-nav">
                            <button
                                type="button"
                                className="source-nav__btn"
                                onClick={() => {
                                    void loadEarlierParagraphs();
                                }}
                                disabled={sourcePaging != null}
                            >
                                {sourcePaging === 'before' ? 'Loading...' : 'Load Earlier'}
                            </button>
                        </div>
                    ) : null}

                    <div className="source-paragraphs">
                        {sourceParagraphs.map((paragraph) => (
                            <article
                                key={paragraph.paragraph_id}
                                className={`source-paragraph ${
                                    paragraph.paragraph_id === sourceAnchor ? 'source-paragraph--anchor' : ''
                                }`}
                            >
                                <div className="source-paragraph__meta">
                                    <span>{paragraph.paragraph_id}</span>
                                    <span>
                                        p. {paragraph.page_start}
                                        {paragraph.page_end !== paragraph.page_start
                                            ? `-${paragraph.page_end}`
                                            : ''}
                                    </span>
                                </div>
                                <p className="source-paragraph__text">
                                    {renderParagraphText(paragraph.text, paragraph.references)}
                                </p>
                            </article>
                        ))}
                    </div>

                    {!sourceLoading && sourceHasNext ? (
                        <div className="source-nav">
                            <button
                                type="button"
                                className="source-nav__btn"
                                onClick={() => {
                                    void loadLaterParagraphs();
                                }}
                                disabled={sourcePaging != null}
                            >
                                {sourcePaging === 'after' ? 'Loading...' : 'Load Later'}
                            </button>
                        </div>
                    ) : null}
                </main>
            </div>
        );
    }

    return (
        <div className="app">
            <header className="topbar">
                <div className="brand">
                    <div className="brand__title">Biblical Muses</div>
                    <div className="brand__subtitle">eng-web-c (OSIS)</div>
                </div>

                <div className="controls">
                    <label className="field">
                        <span>Book</span>
                        <select
                            value={book}
                            onChange={(e) => {
                                setBook(e.target.value);
                                setChapter(1);
                                setChapterInput('1');
                                setSelectedVerse(null);
                            }}
                            disabled={loading || books.length === 0}
                        >
                            {books.map((b) => (
                                <option key={b.osis} value={b.osis}>
                                    {b.name} ({b.osis})
                                </option>
                            ))}
                        </select>
                    </label>

                    <label className="field">
                        <span>Chapter</span>
                        <input
                            type="number"
                            min={1}
                            max={maxChapter}
                            value={chapterInput}
                            onChange={(e) => setChapterInput(e.target.value)}
                            onBlur={applyChapterInput}
                            onKeyDown={(e) => {
                                if (e.key === 'Enter') {
                                    applyChapterInput();
                                }
                            }}
                            disabled={loading || !currentBookMeta}
                        />
                    </label>
                </div>
            </header>

            <main className="layout">
                <section className="panel panel--reader" aria-label="Bible reader">
                    <div className="panel__header">
                        <div className="panel__title">
                            {currentBookMeta?.name ?? book} {chapter}
                        </div>
                        <div className="panel__meta">
                            {selectedVerse != null
                                ? `Selected: ${book}.${chapter}.${selectedVerse}`
                                : 'Click a verse to view commentary'}
                        </div>
                    </div>

                    {error ? <div className="notice notice--error">{error}</div> : null}

                    <div className="verses">
                        {verses.map((v) => {
                            const isSelected = selectedVerse != null && v.verse === selectedVerse;

                            return (
                                <React.Fragment key={v.osis}>
                                    {v.paragraph_start ? (
                                        <>
                                            <br />
                                            <br />
                                        </>
                                    ) : null}
                                    <span
                                        className={`verse ${isSelected ? 'verse--selected' : ''}`}
                                        role="button"
                                        tabIndex={0}
                                        onClick={() => setSelectedVerse(v.verse)}
                                        onKeyDown={(e) => {
                                            if (e.key === 'Enter' || e.key === ' ') {
                                                e.preventDefault();
                                                setSelectedVerse(v.verse);
                                            }
                                        }}
                                        title={v.osis}
                                        aria-pressed={isSelected}
                                    >
                                        <span className="verse__n">{v.verse}</span>
                                        <span className="verse__t">{v.text}</span>
                                    </span>{' '}
                                </React.Fragment>
                            );
                        })}
                    </div>
                </section>

                <section className="panel panel--commentary" aria-label="Commentary">
                    <div className="panel__header">
                        <div className="panel__title">Commentary</div>
                    </div>

                    <div className="placeholder">
                        {selectedVerse == null ? (
                            <div className="placeholder__label">Select a verse to begin.</div>
                        ) : commentaryLoading ? (
                            <div className="placeholder__label">Loading commentary...</div>
                        ) : commentaryError ? (
                            <div className="notice notice--error">{commentaryError}</div>
                        ) : commentary.length === 0 ? (
                            <div className="placeholder__label">No commentary found for this verse.</div>
                        ) : (
                            <div className="commentary-list" role="list">
                                {commentary.map((item) => (
                                    <button
                                        key={`${item.doc_id}:${item.paragraph_id}`}
                                        type="button"
                                        className="commentary-item"
                                        role="listitem"
                                        onClick={() => openSourceViewer(item)}
                                    >
                                        <div className="commentary-item__meta">
                                            <div className="commentary-item__name">
                                                {item.commentator.name}
                                                <span className="commentary-item__title">
                                                    {' '}
                                                    ({item.commentator.title})
                                                </span>
                                            </div>
                                            <div className="commentary-item__source">
                                                Source: {item.source_name}
                                            </div>
                                        </div>
                                        <p className="commentary-item__text">{item.paragraph_text}</p>
                                    </button>
                                ))}
                            </div>
                        )}
                    </div>
                </section>
            </main>
        </div>
    );
}
