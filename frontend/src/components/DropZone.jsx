export function DropZone({ onFile, disabled, children }) {
  function onDragOver(event) {
    event.preventDefault();
  }

  function onDrop(event) {
    event.preventDefault();
    if (disabled) return;
    const next = event.dataTransfer && event.dataTransfer.files && event.dataTransfer.files[0];
    if (next) onFile(next);
  }

  return (
    <div className="dropzone" onDragOver={onDragOver} onDrop={onDrop} data-disabled={disabled ? "true" : "false"}>
      {children}
    </div>
  );
}
