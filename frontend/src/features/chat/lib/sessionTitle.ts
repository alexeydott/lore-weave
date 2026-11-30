// Chat session titles are DB rows, but the two DEFAULT titles ("New Chat",
// "Work Assistant") are FE constants (Chat.tsx / ChatPage.tsx) that were
// stored canonical-English for every locale — including sessions created
// before the chat surface was localized. This display layer maps exactly
// those two known strings to the UI language; LLM-generated and user-renamed
// titles pass through untouched (ui_locale already pins generated titles to
// the UI language). Same pattern as the persona / wiki RU display layers.

const DEFAULT_TITLES: Record<string, string> = {
  'New Chat': 'titles.newChat',
  'Work Assistant': 'titles.workAssistant',
};

export function sessionTitleDisplay(
  title: string,
  t: (key: string) => string,
): string {
  const key = DEFAULT_TITLES[title];
  return key ? t(key) : title;
}
