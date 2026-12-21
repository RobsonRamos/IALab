import { STATUS_LABELS } from "./format";
import type { Status } from "./types";

export function StatusBadge({ status }: Readonly<{ status: Status }>) {
  return <span className={`badge ${status}`}>{STATUS_LABELS[status]}</span>;
}

interface NoticeProps {
  error: string | null;
  loading: boolean;
}

export function Notice({ error, loading }: Readonly<NoticeProps>) {
  if (error)
    return (
      <p className="alert" role="alert">
        {error}
      </p>
    );
  return loading ? <p>Loading</p> : null;
}
