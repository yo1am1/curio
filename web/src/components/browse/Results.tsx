import type { UseQueryResult } from "@tanstack/react-query";
import { motion } from "motion/react";
import { Fragment, useId, type ReactNode } from "react";

import { plural } from "../../domains/format";
import { GridSkeleton } from "../../ui/Skeleton";
import { ErrorMessage, StateMessage } from "../../ui/StateMessage";
import styles from "./Browse.module.css";

/**
 * A results section for a query: a skeleton while the first answer loads, the error with a
 * retry, an empty state, or the items (dimmed while newer ones load). Nothing to search yet
 * shows `idle`. The count, or that nothing was found, is announced to screen readers.
 */
export function Results<T>({
  title,
  query,
  enabled,
  kind,
  idle,
  problem,
  empty,
  caption,
  noun = "result",
  limit,
  titleHidden = false,
  children,
}: {
  title: ReactNode;
  query: Pick<
    UseQueryResult<T[]>,
    | "data"
    | "error"
    | "isPending"
    | "isFetching"
    | "isPlaceholderData"
    | "refetch"
    | "dataUpdatedAt"
  >;
  enabled: boolean;
  kind: "product" | "cocktail" | "book";
  idle?: ReactNode;
  /** Why these inputs cannot be searched, shown instead of results. */
  problem?: string;
  empty: ReactNode;
  caption?: ReactNode;
  noun?: string;
  /** How many items the query asked for: a full list may not be all there is. */
  limit?: number;
  /** The heading is for screen readers only (a visible one sits above). */
  titleHidden?: boolean;
  children: (items: T[]) => ReactNode;
}) {
  const headingId = useId();
  const items = query.data;
  const stale = query.isFetching && query.isPlaceholderData;
  const count = items
    ? `${limit && items.length >= limit ? "Top " : ""}${plural(items.length, noun)}`
    : "";
  // Announces a settled search. It stays mounted, before and after there is a search: a live
  // region that arrives with its text is not read out.
  const announced = problem
    ? `No ${noun}s found.`
    : !enabled || stale
      ? ""
      : items?.length === 0
        ? `No ${noun}s found.`
        : count;
  const status = (
    <p className="visually-hidden" role="status">
      {announced}
    </p>
  );
  if (problem) {
    return (
      <>
        {status}
        <StateMessage>{problem}</StateMessage>
      </>
    );
  }
  if (!enabled) {
    return (
      <>
        {status}
        {idle ? <StateMessage tone="hint">{idle}</StateMessage> : null}
      </>
    );
  }
  return (
    <>
      {status}
      <motion.section
        className={styles.results}
        aria-labelledby={headingId}
        aria-busy={query.isFetching}
        data-stale={stale ? "true" : undefined}
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.3 }}
      >
        <div className={styles.resultsHead}>
          <h2 id={headingId} className={titleHidden ? "visually-hidden" : styles.resultsTitle}>
            {title}
          </h2>
          {items?.length ? <span className={styles.count}>{count}</span> : null}
        </div>
        {caption ? <p className={styles.caption}>{caption}</p> : null}
        {query.error && !items ? (
          <ErrorMessage
            error={query.error}
            retry={() => {
              void query.refetch();
            }}
          />
        ) : query.isPending || !items ? (
          <GridSkeleton kind={kind} count={kind === "cocktail" ? 6 : 8} />
        ) : items.length === 0 ? (
          <StateMessage>{empty}</StateMessage>
        ) : (
          // New results replay the cards' staggered entry.
          <Fragment key={query.dataUpdatedAt}>{children(items)}</Fragment>
        )}
      </motion.section>
    </>
  );
}
