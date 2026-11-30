// RU display layer over the system persona catalog. The roleplay_scripts
// rows are English content (interview scenarios are deliberately conducted
// in English — `scenario.language: "en"`); this overlay localizes the
// CATALOG PRESENTATION (name + description) for the picker, keyed by the
// stable script `code` (migration seed: faang_swe / behavioral_hr /
// system_design). Same pattern as the wiki kind/attribute RU overlay and
// the tool-catalog RU display layer: unknown codes (user/book tiers) fall
// back to the row itself, and non-RU locales always see the raw content.

interface PersonaText {
  name: string;
  description: string | null;
}

const RU_PERSONAS: Record<string, PersonaText> = {
  faang_swe: {
    name: 'FAANG SWE-интервью',
    description:
      'Собеседование уровня senior software-инженера: короткий разогрев, раунд кодинга и решения задач, затем завершение.',
  },
  behavioral_hr: {
    name: 'Поведенческое (HR) интервью',
    description:
      'Поведенческое интервью по STAR-историям: мотивация, командная работа, конфликт и результат.',
  },
  system_design: {
    name: 'Интервью по системному дизайну',
    description:
      'Собеседование по системному дизайну уровня senior: требования, высокоуровневый дизайн, глубокие разборы и компромиссы.',
  },
};

export function personaDisplay(
  code: string,
  fallback: PersonaText,
  language: string,
): PersonaText {
  if (language === 'ru' || language.startsWith('ru-')) {
    const ru = RU_PERSONAS[code];
    if (ru) return ru;
  }
  return fallback;
}
