import { useTranslation } from "react-i18next";
import { Feedback } from "../Feedback";
import type { DragEvent } from "react";
export function FileSelector({
  file,
  choose,
  oversized,
}: {
  file?: File;
  choose: (file?: File) => void;
  oversized: boolean;
}) {
  const { t, i18n } = useTranslation();
  function drop(event: DragEvent<HTMLLabelElement>) {
    event.preventDefault();
    choose(event.dataTransfer.files[0]);
  }
  return (
    <>
      <label
        className="drop"
        onDragOver={(event) => event.preventDefault()}
        onDrop={drop}
      >
        {t("file")}
        <input
          type="file"
          accept=".csv,text/csv"
          onChange={(event) => choose(event.target.files?.[0])}
        />
        {file && (
          <strong>
            {file.name} ·{" "}
            {t("bytes", {
              size: file.size.toLocaleString(i18n.language),
            })}
          </strong>
        )}
      </label>
      {oversized && <Feedback error="file_too_large" />}
    </>
  );
}
