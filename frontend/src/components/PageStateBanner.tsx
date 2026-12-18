interface ErrorBannerProps {
  errors: string[];
  title?: string;
}

export function ErrorBanner({ errors, title }: ErrorBannerProps) {
  if (errors.length === 0) {
    return null;
  }

  return (
    <div className="alert alert-error" role="alert">
      {title && (
        <div className="alert-title">
          <strong>{title}</strong>
        </div>
      )}
      {errors.length === 1 ? (
        errors[0]
      ) : (
        <ul className="alert-list">
          {errors.map((err, idx) => (
            <li key={idx}>{err}</li>
          ))}
        </ul>
      )}
    </div>
  );
}

interface LoadingStateProps {
  message?: string;
}

export function LoadingState({ message = 'Loading data...' }: LoadingStateProps) {
  return (
    <div className="loading-state" role="status" aria-live="polite">
      <span className="spinner spinner-dark" aria-hidden="true" />
      <span>{message}</span>
    </div>
  );
}
