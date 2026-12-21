import { useState } from "react";
import { upload, type ImportResult, type Coverage } from "../api/imports";
import { ApiError } from "../api/client";
import type { Account } from "../api/accounts";
import { isOversized, validCoverage } from "../domain/statementImport";
import { useSubmission } from "./useResource";

export function useStatementImport(base: string, available: Account[]) {
  const [accountId, setAccountId] = useState("");
  const [file, setFile] = useState<File>();
  const [complete, setComplete] = useState(false);
  const [result, setResult] = useState<ImportResult>();
  const [confirmed, setConfirmed] = useState(false);
  const { pending, error, run } = useSubmission();
  const target = available.find((item) => item.id === accountId);
  function choose(chosen?: File) {
    if (!pending) {
      setFile(chosen);
      setResult(undefined);
      setConfirmed(false);
    }
  }

  const oversized = file ? isOversized(file) : false;
  const requiresConfirmation = target?.bank_provider === "raiffeisen";
  const canSubmit =
    !!target &&
    !!file &&
    !oversized &&
    !pending &&
    (!requiresConfirmation || confirmed);
  function selectAccount(id: string) {
    setAccountId(id);
    setConfirmed(false);
    setResult(undefined);
  }
  function declareCoverage(value: boolean) {
    setComplete(value);
    setResult(undefined);
  }
  function submit(coverage: Coverage) {
    if (!canSubmit || !target || !file) return;
    setResult(undefined);
    void run(async () => {
      if (complete && !validCoverage(coverage))
        throw new ApiError("invalid_coverage");
      setResult(
        await upload(base, target, file, complete ? coverage : undefined),
      );
    }, "unknownOutcome");
  }
  return {
    selection: {
      accountId,
      selectAccount,
      target,
      confirmed,
      setConfirmed,
      requiresConfirmation,
    },
    fileInput: { file, choose, oversized },
    coverageInput: { complete, onChange: declareCoverage },
    canSubmit,
    pending,
    submit,
    result,
    error,
  };
}
