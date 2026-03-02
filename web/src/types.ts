export interface BibleBook {
    osis: string;
    name: string;
    chapters: number;
}

export interface BibleVerse {
    osis: string;
    verse: number;
    text: string;
    paragraph_start: boolean;
}

export interface BibleBooksResponse {
    bible_id: string;
    books: BibleBook[];
}

export interface BibleChapterResponse {
    bible_id: string;
    book: string;
    chapter: number;
    verses: BibleVerse[];
}

export interface CommentaryIdentity {
    id: string;
    name: string;
    title: string;
}

export interface CommentaryResult {
    doc_id: string;
    commentator: CommentaryIdentity;
    source_name: string;
    paragraph_id: string;
    paragraph_text: string;
    score: number;
    evidence_ref_ids: string[];
}

export interface CommentaryVerseResponse {
    osis: string;
    results: CommentaryResult[];
}

export interface SourceReference {
    ref_id: string;
    raw: string;
    start_osis: string;
    end_osis: string;
    start_index: number;
    end_index: number;
    confidence: number;
}

export interface SourceParagraph {
    paragraph_id: string;
    page_start: number;
    page_end: number;
    text: string;
    label: 'body' | 'non_body';
    label_confidence: number;
    references: SourceReference[];
}

export interface SourceWindowResponse {
    doc_id: string;
    source: {
        doc_id?: string;
        source_name?: string;
        commentator?: CommentaryIdentity;
        created_at?: string;
        page_count?: number;
    };
    anchor: string;
    paragraphs: SourceParagraph[];
    has_prev: boolean;
    has_next: boolean;
    prev_anchor: string | null;
    next_anchor: string | null;
}

export interface SourceBeforeResponse {
    doc_id: string;
    source: SourceWindowResponse['source'];
    cursor: string;
    paragraphs: SourceParagraph[];
    has_prev: boolean;
}

export interface SourceAfterResponse {
    doc_id: string;
    source: SourceWindowResponse['source'];
    cursor: string;
    paragraphs: SourceParagraph[];
    has_next: boolean;
}
