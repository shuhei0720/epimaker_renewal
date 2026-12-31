// 「Xで共有」の文面とURL（EP-11）。
export function shareText(title: string, body: string): string {
  return `${title} - ${body} #エピソード #epimaker`;
}

export function shareUrl(title: string, body: string): string {
  return `https://twitter.com/intent/tweet?text=${encodeURIComponent(shareText(title, body))}`;
}
