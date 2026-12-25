import { RefreshCw } from "lucide-react";

import { Button } from "../../ui/Button";
import styles from "./Details.module.css";

export function DetailSkeleton({ ratio }: { ratio: string }) {
  return (
    <div className={styles.layout} aria-busy="true" aria-label="Loading">
      <div className={styles.skeleton} style={{ aspectRatio: ratio }} />
      <div className={styles.info}>
        <div className={styles.skeleton} style={{ height: "2.2rem", width: "75%" }} />
        <div className={styles.skeleton} style={{ width: "45%" }} />
        <div className={styles.skeleton} style={{ height: "6rem" }} />
      </div>
    </div>
  );
}

export function DetailError({ error }: { error: Error }) {
  return (
    <p className={`${styles.empty} ${styles.error}`} role="alert">
      {error.message}
    </p>
  );
}

/** A related list that failed to load: not the same as an empty one. */
export function ListError({ retry }: { retry: () => void }) {
  return (
    <div className={styles.listError} role="alert">
      <p>Could not load this list.</p>
      <Button size="sm" icon={<RefreshCw />} onClick={retry}>
        Try again
      </Button>
    </div>
  );
}
