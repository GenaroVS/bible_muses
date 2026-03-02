import type {
    BibleBooksResponse,
    BibleChapterResponse,
    CommentaryVerseResponse,
    SourceAfterResponse,
    SourceBeforeResponse,
    SourceWindowResponse,
} from './types';

const API_BASE = 'http://localhost:8000';

async function apiGet<T>(path: string): Promise<T> {
    const res = await fetch(`${API_BASE}${path}`);

    if (!res.ok) {
        const text = await res.text();
        throw new Error(`API ${res.status}: ${text || res.statusText}`);
    }

    return (await res.json()) as T;
}

export function fetchBibleBooks(): Promise<BibleBooksResponse> {
    return apiGet('/bible/books');
}

export function fetchBibleChapter(book: string, chapter: number): Promise<BibleChapterResponse> {
    return apiGet(`/bible/${encodeURIComponent(book)}/${chapter}`);
}

export function fetchCommentaryForVerse(
    book: string,
    chapter: number,
    verse: number,
): Promise<CommentaryVerseResponse> {
    return apiGet(`/commentary/${encodeURIComponent(book)}/${chapter}/${verse}`);
}

export function fetchSourceParagraphWindow(
    docId: string,
    anchor: string,
    before = 20,
    after = 20,
    includeNonBody = false,
): Promise<SourceWindowResponse> {
    const params = new URLSearchParams({
        anchor,
        before: String(before),
        after: String(after),
        include_non_body: includeNonBody ? 'true' : 'false',
    });
    return apiGet(`/sources/${encodeURIComponent(docId)}/paragraphs/window?${params.toString()}`);
}

export function fetchSourceParagraphsBefore(
    docId: string,
    cursor: string,
    limit = 20,
    includeNonBody = false,
): Promise<SourceBeforeResponse> {
    const params = new URLSearchParams({
        cursor,
        limit: String(limit),
        include_non_body: includeNonBody ? 'true' : 'false',
    });
    return apiGet(`/sources/${encodeURIComponent(docId)}/paragraphs/before?${params.toString()}`);
}

export function fetchSourceParagraphsAfter(
    docId: string,
    cursor: string,
    limit = 20,
    includeNonBody = false,
): Promise<SourceAfterResponse> {
    const params = new URLSearchParams({
        cursor,
        limit: String(limit),
        include_non_body: includeNonBody ? 'true' : 'false',
    });
    return apiGet(`/sources/${encodeURIComponent(docId)}/paragraphs/after?${params.toString()}`);
}
