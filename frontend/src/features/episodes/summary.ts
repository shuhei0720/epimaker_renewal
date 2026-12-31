// 5W1H1D の入力を、空でないものだけ「、」でつないで要約にする（EP-02）。
export function buildSummary(values: readonly string[]): string {
  return values.filter((value) => value.trim() !== "").join("、");
}
