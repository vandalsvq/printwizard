"""Юнит-тесты для transform-модулей."""

import os
import sys
import unittest

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
TOOLS_DIR = os.path.dirname(THIS_DIR)
sys.path.insert(0, TOOLS_DIR)

from transform import callouts, frontmatter, images, links, sections, toc  # noqa: E402


class FrontmatterTests(unittest.TestCase):
    def test_strip_basic(self):
        text = "---\nlayout: default\ntitle: Foo\n---\n\nbody"
        meta, body = frontmatter.strip_frontmatter(text)
        self.assertEqual(meta, {"layout": "default", "title": "Foo"})
        self.assertEqual(body.strip(), "body")

    def test_strip_quoted_value(self):
        text = '---\ntitle: "Foo Bar"\n---\nbody'
        meta, body = frontmatter.strip_frontmatter(text)
        self.assertEqual(meta["title"], "Foo Bar")

    def test_no_frontmatter(self):
        text = "# Heading\nbody"
        meta, body = frontmatter.strip_frontmatter(text)
        self.assertEqual(meta, {})
        self.assertEqual(body, text)

    def test_ensure_h1_when_missing(self):
        text = "## Subheading"
        result = frontmatter.ensure_h1(text, {"title": "Глава"})
        self.assertTrue(result.startswith("# Глава"))

    def test_ensure_h1_when_present(self):
        text = "# Already\ncontent"
        result = frontmatter.ensure_h1(text, {"title": "Other"})
        self.assertEqual(result, text)

    def test_apply_full(self):
        text = "---\ntitle: T\n---\n\nbody"
        result = frontmatter.apply(text)
        self.assertTrue(result.startswith("# T"))
        self.assertIn("body", result)


class TocTests(unittest.TestCase):
    def test_remove_details_block(self):
        text = (
            "before\n\n"
            '<details open markdown="block">\n'
            "  <summary>Содержание</summary>\n"
            "  {: .text-delta }\n"
            "1. TOC\n"
            "{:toc}\n"
            "</details>\n\n"
            "after"
        )
        result = toc.apply(text)
        self.assertNotIn("<details", result)
        self.assertNotIn("{:toc}", result)
        self.assertIn("before", result)
        self.assertIn("after", result)

    def test_remove_no_toc_marker(self):
        text = "# Heading\n{: .no_toc }\n\nbody"
        result = toc.apply(text)
        self.assertNotIn(".no_toc", result)
        self.assertIn("# Heading", result)
        self.assertIn("body", result)


class CalloutsTests(unittest.TestCase):
    def test_note_with_title_and_body(self):
        text = ":::note[Информация]\nТекст замечания.\n:::"
        result = callouts.apply(text)
        self.assertIn("Замечание (Информация): Текст замечания.", result)
        self.assertNotIn(":::", result)

    def test_caution(self):
        text = ":::caution[Важно]\nНе делайте этого.\n:::"
        result = callouts.apply(text)
        self.assertIn("Важно (Важно): Не делайте этого.", result)

    def test_note_with_title_without_body(self):
        text = ":::note[Доступно с версии 2026.3]\n:::"
        result = callouts.apply(text)
        self.assertIn("Замечание: Доступно с версии 2026.3", result)
        self.assertNotIn(":::", result)

    def test_note_without_body_before_another_aside(self):
        text = (
            ":::note[Доступно с версии 2026.3]\n:::\n\n"
            "Обычный абзац.\n\n"
            ":::caution[Важно]\nНе делайте этого.\n:::"
        )
        result = callouts.apply(text)
        self.assertIn("Замечание: Доступно с версии 2026.3", result)
        self.assertIn("Важно (Важно): Не делайте этого.", result)
        self.assertIn("Обычный абзац.", result)
        self.assertNotIn(":::", result)

    def test_note_without_title(self):
        text = ":::note\nНаходится в разработке.\n:::"
        result = callouts.apply(text)
        self.assertIn("Замечание: Находится в разработке.", result)


class ImagesTests(unittest.TestCase):
    def test_html_img_with_alt(self):
        text = '<img src="./../img/foo.png" alt="Схема">'
        result = images.apply(text)
        self.assertEqual(result, "[Иллюстрация: Схема]")

    def test_html_img_without_alt(self):
        text = '<img src="./../img/foo.png">'
        result = images.apply(text)
        self.assertEqual(result, "[Иллюстрация]")

    def test_md_image(self):
        text = "![alt text](./img/foo.png)"
        result = images.apply(text)
        self.assertEqual(result, "[Иллюстрация: alt text]")

    def test_p_center_unwrap(self):
        text = '<p align="center">\n<img src="x.png">\nText\n</p>'
        result = images.apply(text)
        self.assertNotIn("<p", result)
        self.assertNotIn("</p>", result)
        self.assertIn("Text", result)


class LinksTests(unittest.TestCase):
    def test_inline_reference_expansion(self):
        text = "Look at [target][1].\n\n[1]: ./other.html#anchor\n"
        result = links.inline_references(text)
        self.assertIn("[target](./other.html#anchor)", result)
        self.assertNotIn("[1]:", result)

    def test_resolve_inline_with_resolver(self):
        def resolver(target_file, anchor):
            if target_file == "guide/other.md":
                return "topic.bar"
            return None

        text = "[ref text](./other.html#anchor)"
        result = links.apply(text, "guide/cur.md", resolver)
        self.assertEqual(result, "ref text (см. topic: topic.bar)")

    def test_unresolved_link_keeps_text(self):
        def resolver(target_file, anchor):
            return None

        text = "[ref text](./missing.html)"
        result = links.apply(text, "guide/cur.md", resolver)
        self.assertEqual(result, "ref text")

    def test_bracket_template_without_ref_def_preserved(self):
        def resolver(target_file, anchor):
            return None

        text = (
            "Имя вида `[ИмяПараметра][Индекс]` и **[ИмяПараметра][Индекс]** "
            "сохраняются целиком."
        )
        inlined = links.inline_references(text)
        result = links.apply(inlined, "guide/cur.md", resolver)
        self.assertIn("`[ИмяПараметра][Индекс]`", result)
        self.assertIn("**[ИмяПараметра][Индекс]**", result)

    def test_code_spans_and_fences_not_rewritten_as_links(self):
        def resolver(target_file, anchor):
            if target_file == "guide/other.md":
                return "topic.bar"
            return None

        text = (
            "См. [`Метод()`](./other.html), но не `[Метод](./other.html)` "
            "и не `[a][1]`.\n\n"
            "```markdown\n"
            "[в блоке](./other.html)\n"
            "[ref][1]\n\n"
            "[1]: ./other.html\n"
            "```\n\n"
            "[внешняя][1]\n\n"
            "[1]: ./other.html\n"
        )
        inlined = links.inline_references(text)
        result = links.apply(inlined, "guide/cur.md", resolver)
        self.assertIn("`Метод()` (см. topic: topic.bar)", result)
        self.assertIn("`[Метод](./other.html)`", result)
        self.assertIn("`[a][1]`", result)
        self.assertIn("[в блоке](./other.html)", result)
        self.assertIn("[ref][1]", result)
        self.assertIn("[1]: ./other.html", result)
        self.assertIn("внешняя (см. topic: topic.bar)", result)


class SectionsTests(unittest.TestCase):
    def test_split_h2(self):
        text = "# H1\n\nintro\n\n## A\n\nbody-a\n\n## B\n\nbody-b\n"
        result = sections.split_h2_sections(text)
        self.assertEqual(len(result), 2)
        self.assertEqual(result[0]["heading"], "A")
        self.assertEqual(result[0]["body"].strip(), "body-a")
        self.assertEqual(result[1]["heading"], "B")
        self.assertEqual(result[1]["body"].strip(), "body-b")

    def test_split_h2_keeps_long_prologue(self):
        prologue = "описание механизма. " * 25  # заведомо длиннее порога
        text = f"# Перенос строки\n\n{prologue}\n\n## Подведём итоги\n\nитог\n"
        result = sections.split_h2_sections(text)
        self.assertEqual(len(result), 2)
        self.assertEqual(result[0]["heading"], "Перенос строки")
        self.assertIn("описание механизма", result[0]["body"])
        self.assertEqual(result[1]["heading"], "Подведём итоги")

    def test_split_h2_drops_short_prologue(self):
        text = "# H1\n\nintro\n\n## A\n\nbody-a\n"
        result = sections.split_h2_sections(text)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["heading"], "A")

    def test_split_h2_prologue_without_h1(self):
        text = "интро без заголовка. " * 30 + "\n\n## A\n\nbody-a\n"
        result = sections.split_h2_sections(text)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["heading"], "A")

    def test_slugify_cyrillic(self):
        self.assertEqual(sections.slugify("ПередИнициализацией"), "перединициализацией")

    def test_slugify_with_spaces(self):
        self.assertEqual(sections.slugify("Структура ДанныеМакета"), "структура-данныемакета")

    def test_slugify_keeps_double_hyphen(self):
        """Слаг обязан совпасть с github-slugger: пунктуация выброшена,
        два пробела вокруг тире дали два дефиса, схлопывать их нельзя —
        иначе ссылка `#areamethod--способ-вывода` не найдётся в индексе."""
        self.assertEqual(
            sections.slugify("Area.Method — способ вывода"),
            "areamethod--способ-вывода",
        )

    def test_slugify_keeps_trailing_hyphen(self):
        self.assertEqual(
            sections.slugify('ЗагрузитьИзPDWX(АдресХранилища, Пароль = "")'),
            "загрузитьизpdwxадресхранилища-пароль--",
        )

    def test_subheadings_inside_section(self):
        text = "## Sec\n\n### Sub1\n\n### Sub2\n"
        result = sections.split_h2_sections(text)
        self.assertEqual(len(result[0]["subheadings"]), 2)
        self.assertEqual(result[0]["subheadings"][0]["heading"], "Sub1")
        self.assertEqual(result[0]["subheadings"][0]["anchor"], "sub1")

    def test_split_subsections(self):
        body = (
            "Вводная.\n\n### Первый\n\nТекст.\n\n#### Глубже\n\nЕщё.\n\n"
            "### Второй\n\nТекст два."
        )
        intro, children = sections.split_subsections(body, 3)
        self.assertEqual(intro, "Вводная.")
        self.assertEqual([c["heading"] for c in children], ["Первый", "Второй"])
        self.assertIn("#### Глубже", children[0]["body"])
        self.assertEqual([s["anchor"] for s in children[0]["subheadings"]], ["глубже"])
        self.assertEqual(children[1]["subheadings"], [])

    def test_split_subsections_without_headings(self):
        intro, children = sections.split_subsections("Только текст.\n\n#### Глубже", 3)
        self.assertEqual(intro, "Только текст.\n\n#### Глубже")
        self.assertEqual(children, [])

    def test_subheadings_include_h4(self):
        """Типы полей набора описаны на уровне H4, и ссылки ведут туда."""
        text = "## Sec\n\n### Sub\n\n#### Поле свойства\n"
        result = sections.split_h2_sections(text)
        anchors = [h["anchor"] for h in result[0]["subheadings"]]
        self.assertIn("поле-свойства", anchors)


if __name__ == "__main__":
    unittest.main()
