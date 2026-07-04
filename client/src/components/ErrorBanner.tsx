interface ErrorBannerProps {
  title?: string;
  message: string;
  details?: string[];
  onAskAiToFix?: () => void;
  onEditSql?: () => void;
  onDismiss?: () => void;
}

export function ErrorBanner({ title = "Something went wrong", message, details, onAskAiToFix, onEditSql, onDismiss }: ErrorBannerProps) {
  return (
    <div className="panel error-banner" role="alert">
      <strong>{title}</strong>
      <p>{message}</p>
      {details && details.length > 0 && (
        <ul className="note-list">
          {details.map((d, i) => (
            <li key={i}>{d}</li>
          ))}
        </ul>
      )}
      <div className="actions">
        {onAskAiToFix && (
          <button type="button" className="btn btn-secondary" onClick={onAskAiToFix}>
            Ask AI to fix
          </button>
        )}
        {onEditSql && (
          <button type="button" className="btn btn-secondary" onClick={onEditSql}>
            Edit SQL
          </button>
        )}
        {onDismiss && (
          <button type="button" className="link-btn" onClick={onDismiss}>
            Start over
          </button>
        )}
      </div>
    </div>
  );
}
