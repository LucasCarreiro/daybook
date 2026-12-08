import pytest

from daybook.journal.markup import plain, render, split_blocks, trim_url


def html(text):
    return str(render(text))


def test_empty_text_renders_nothing():
    assert html("") == ""
    assert html("\n\n  \n") == ""


def test_paragraphs_and_line_breaks():
    assert html("one\ntwo\n\nthree") == "<p>one<br>\ntwo</p>\n<p>three</p>"


def test_windows_and_old_mac_line_endings():
    assert html("a\r\nb\rc") == "<p>a<br>\nb<br>\nc</p>"


def test_html_is_escaped():
    out = html("<script>alert('x')</script> & <b>bold</b>")
    assert "<script>" not in out
    assert "&lt;script&gt;" in out
    assert "&amp;" in out
    assert "&lt;b&gt;" in out


def test_render_returns_safe_string():
    assert hasattr(render("x"), "__html__")


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("**bold**", "<strong>bold</strong>"),
        ("*soft*", "<em>soft</em>"),
        ("_soft_", "<em>soft</em>"),
        ("~~gone~~", "<del>gone</del>"),
        ("`x < y`", "<code>x &lt; y</code>"),
        ("**bold** and *soft*", "<strong>bold</strong> and <em>soft</em>"),
    ],
)
def test_inline_styles(source, expected):
    assert html(source) == f"<p>{expected}</p>"


@pytest.mark.parametrize(
    "source",
    ["snake_case_name", "2 * 3 * 4", "a ** b", "price_in_euros and_more", "** not bold **", "_ spaced _"],
)
def test_lookalikes_stay_plain(source):
    out = html(source)
    assert "<em>" not in out
    assert "<strong>" not in out


def test_code_spans_protect_their_content():
    assert html("`**not bold**`") == "<p><code>**not bold**</code></p>"


def test_links_are_made_from_web_addresses():
    out = html("see https://example.com/a?b=1&c=2 now")
    assert '<a href="https://example.com/a?b=1&amp;c=2" rel="nofollow noopener noreferrer">' in out
    assert out.endswith(" now</p>")


def test_trailing_punctuation_is_not_part_of_a_link():
    out = html("Read https://example.com/page.")
    assert 'href="https://example.com/page"' in out
    assert out.endswith("</a>.</p>")


def test_closing_parenthesis_outside_the_link():
    out = html("(see https://example.com/x)")
    assert 'href="https://example.com/x"' in out
    assert "</a>)" in out


def test_balanced_parentheses_stay_in_the_link():
    out = html("https://en.example.org/wiki/Bread_(food)")
    assert 'href="https://en.example.org/wiki/Bread_(food)"' in out


def test_only_http_links():
    out = html("javascript:alert(1) and ftp://files.example.com")
    assert "<a " not in out


def test_quotes_do_not_break_out_of_the_link():
    out = html('"https://example.com"onmouseover=x')
    assert 'href="https://example.com"' in out
    assert "onmouseover=x</a>" not in out
    assert "&quot;" in out


def test_bare_scheme_is_not_a_link():
    assert "<a " not in html("https://")


def test_emphasis_inside_links_is_not_applied():
    out = html("https://example.com/_private_/page")
    assert "<em>" not in out


def test_bullet_list():
    assert html("- milk\n- eggs\n* bread") == "<ul><li>milk</li><li>eggs</li><li>bread</li></ul>"


def test_numbered_list_keeps_its_start():
    assert html("1. first\n2. second") == "<ol><li>first</li><li>second</li></ol>"
    assert html("3) third\n4) fourth").startswith('<ol start="3">')


def test_task_items():
    out = html("- [ ] call mum\n- [x] water plants")
    assert '<li class="task"><input type="checkbox" disabled> call mum</li>' in out
    assert '<li class="task done"><input type="checkbox" disabled checked> water plants</li>' in out


def test_quote_block():
    assert html("> to be\n> or not") == "<blockquote><p>to be<br>\nor not</p></blockquote>"


def test_quote_markers_are_recognised_before_escaping():
    assert html("> a & b").startswith("<blockquote><p>a &amp; b")


@pytest.mark.parametrize("line", ["---", "***", "___", "  -----  "])
def test_dividers(line):
    assert html(f"above\n{line}\nbelow") == "<p>above</p>\n<hr>\n<p>below</p>"


def test_switching_block_kinds_without_blank_lines():
    out = html("Shopping:\n- apples\n- pears\nThat was it.")
    assert out == "<p>Shopping:</p>\n<ul><li>apples</li><li>pears</li></ul>\n<p>That was it.</p>"


def test_list_items_support_inline_styles():
    assert html("- **big** day") == "<ul><li><strong>big</strong> day</li></ul>"


def test_split_blocks_kinds():
    kinds = [block.kind for block in split_blocks("a\n\n- b\n1. c\n> d\n---")]
    assert kinds == ["text", "bullet", "number", "quote", "rule"]


def test_trim_url():
    assert trim_url("https://x.org/a.") == ("https://x.org/a", ".")
    assert trim_url("https://x.org/a?!") == ("https://x.org/a", "?!")
    assert trim_url("https://x.org/(a)") == ("https://x.org/(a)", "")
    assert trim_url("https://x.org/a))") == ("https://x.org/a", "))")


def test_plain_strips_formatting():
    source = "**Big** news:\n\n- [x] *done*\n- `code`\n\n> quoted ~~text~~ https://example.com"
    assert plain(source) == "Big news: done; code quoted text https://example.com"


def test_plain_of_nothing():
    assert plain("") == ""
