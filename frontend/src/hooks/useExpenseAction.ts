import { useSubmission } from "./useResource";
export function useExpenseAction() {
  const { pending, error, run } = useSubmission();
  function save(
    action: () => Promise<string>,
    destination?: (id: string) => string,
  ) {
    void run(async () => {
      const id = await action();
      if (destination) window.location.assign(destination(id));
      else window.location.reload();
    });
  }
  return { pending, error, save };
}
