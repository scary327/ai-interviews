import { useAtom, useSetAtom } from "jotai";
import { atomWithStorage, RESET } from "jotai/utils";
import { useCallback } from "react";

/**
 * Черновики ответов по собеседованиям: не теряются при перезагрузке
 * и при переходе между страницами. Ключ — id собеседования.
 */
const draftsAtom = atomWithStorage<Record<string, string>>("interview-drafts", {});

export const useDraft = (interviewId: string) => {
    const [drafts, setDrafts] = useAtom(draftsAtom);

    const setDraft = useCallback(
        (next: string | ((current: string) => string)) =>
            setDrafts((prev) => {
                const { [interviewId]: current = "", ...rest } = prev;
                const text = typeof next === "function" ? next(current) : next;
                return text ? { ...rest, [interviewId]: text } : rest;
            }),
        [interviewId, setDrafts]
    );

    return [drafts[interviewId] ?? "", setDraft] as const;
};

/** Стирает все черновики — и в памяти, и в localStorage */
export const useClearDrafts = () => {
    const setDrafts = useSetAtom(draftsAtom);
    return useCallback(() => setDrafts(RESET), [setDrafts]);
};
