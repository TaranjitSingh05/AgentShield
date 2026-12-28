export function ErrorNote({ error }) {
  if (!error) return null;
  const unauthorized = error.code === "unauthorized" || error.status === 401;
  const message = typeof error.message === "string" ? error.message : "The request failed.";
  return (
    <div className="banner" role="alert">
      <p>{message}</p>
      {unauthorized ? (
        <p>
          <a href="#/advanced/settings">Open settings to enter the API key for this tab.</a>
        </p>
      ) : null}
    </div>
  );
}
