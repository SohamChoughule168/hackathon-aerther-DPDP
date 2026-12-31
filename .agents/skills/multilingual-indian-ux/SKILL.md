---
name: multilingual-indian-ux
description: Multilingual UX patterns for English, Hindi, and Marathi in the DPDP Consent Manager. Use when implementing i18n, localized UI text, language switching, and culturally appropriate consent UX.
---

# Multilingual Indian UX

## When to activate
Use this skill whenever a task involves implementing internationalization (i18n), localized UI text, language switching, or consent UX patterns for Indian citizens in English, Hindi, and Marathi.

## Supported languages

| Code | Language | Script | Notes |
|------|----------|--------|-------|
| `en` | English | Latin | Default/fallback language |
| `hi` | Hindi | Devanagari | Primary Indian language |
| `mr` | Marathi | Devanagari | Primary Indian language (Maharashtra) |

## i18n implementation patterns

1. **Translation files**: JSON key-value pairs per language under `apps/citizen-web/src/locales/{en,hi,mr}.json` and `apps/admin-web/src/locales/{en,hi,mr}.json`.
2. **Language detection**: Browser language preference, user selection, with `en` as fallback.
3. **Language switcher**: Persistent language selector in UI; stores preference in localStorage.
4. **RTL not required**: All three scripts are LTR (Latin and Devanagari).
5. **Date/number formats**: Indian formats (DD/MM/YYYY, Indian numbering with lakhs/crores).

## Consent UX patterns (multilingual)

1. **Explicit consent text**: Never use pre-ticked checkboxes in any language.
2. **Unbundled consent**: Each purpose presented separately in the user's language.
3. **One-tap withdrawal**: Withdrawal button equally prominent in all languages.
4. **Consent receipt**: Generated in the user's selected language.
5. **Legal terms**: Hindi and Marathi translations reviewed by human (not machine-only).

## UI component considerations

1. **Font support**: Use fonts that support Devanagari (Hindi/Marathi) and Latin (English).
2. **Text expansion**: Hindi/Marathi text may be longer; allow flexible container widths.
3. **Font sizes**: Devanagari may need slightly larger sizes for readability.
4. **Placeholder text**: Language-appropriate placeholders in all three languages.

## Accessibility + multilingual

1. **Screen reader support**: `lang` attribute set correctly per language section.
2. **WCAG 2.2**: Applies equally across all three languages.
3. **Keyboard navigation**: Fully functional in all languages.
4. **Color contrast**: Maintained across language variants.

## Security
- No secrets in translation files.
- Translation keys do not expose internal identifiers.
- Human review of Hindi/Marathi legal consent text.

## References
- Blueprint: Citizen-First DPDP Consent Manager (Aether'27) — four citizen screens, EN/HI/MR
- W3C Internationalization guidelines
