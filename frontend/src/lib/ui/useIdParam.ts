import { useParams } from "react-router";
import { parseId } from "../recordId.ts";

// URL の :id を番号として読む。番号でなければ null（呼び出し側で「ページが見つかりません」にする）
export function useIdParam(): number | null {
  return parseId(useParams().id);
}
