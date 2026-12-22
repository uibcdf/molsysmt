//! Reading and writing data documents using CIF 1.1 text syntax.
//!
//! Values borrow their original lexemes. This preserves the distinction between
//! missing values and quoted text, and avoids copying individual values while parsing.

use std::borrow::Cow;
use std::collections::HashSet;
use std::fmt;

type Table<T> = (bool, Vec<T>, Vec<T>);
pub type Document<T> = Vec<(T, Vec<Table<T>>)>;

const MAX_OUTPUT_LINE: usize = 2048;

#[derive(Debug)]
pub struct ParseError {
    offset: usize,
    reason: &'static str,
}

impl fmt::Display for ParseError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{} at byte {}", self.reason, self.offset)
    }
}

fn error(offset: usize, reason: &'static str) -> ParseError {
    ParseError { offset, reason }
}

fn whitespace(byte: u8) -> bool {
    matches!(byte, b' ' | b'\t' | b'\n' | b'\r')
}

fn newline(byte: u8) -> bool {
    matches!(byte, b'\n' | b'\r')
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum Kind {
    Block,
    Tag,
    Loop,
    Value,
}

#[derive(Clone, Copy)]
struct Token<'a> {
    text: &'a str,
    offset: usize,
    kind: Kind,
}

struct Lexer<'a> {
    input: &'a str,
    offset: usize,
}

impl<'a> Lexer<'a> {
    fn next(&mut self) -> Result<Option<Token<'a>>, ParseError> {
        let bytes = self.input.as_bytes();
        while let Some(&byte) = bytes.get(self.offset) {
            if whitespace(byte) {
                self.offset += 1;
            } else if byte == b'#' {
                while self.offset < bytes.len() && !newline(bytes[self.offset]) {
                    self.offset += 1;
                }
            } else {
                break;
            }
        }
        let start = self.offset;
        let Some(&first) = bytes.get(start) else {
            return Ok(None);
        };
        let (end, kind) = match first {
            b'\'' | b'"' => (self.quoted_end(start, first)?, Kind::Value),
            b';' if start == 0 || newline(bytes[start - 1]) => {
                (self.text_field_end(start)?, Kind::Value)
            }
            _ => {
                let end = bytes[start..]
                    .iter()
                    .position(|byte| whitespace(*byte))
                    .map_or(bytes.len(), |length| start + length);
                (end, bare_kind(&self.input[start..end], start)?)
            }
        };
        self.offset = end;
        Ok(Some(Token {
            text: &self.input[start..end],
            offset: start,
            kind,
        }))
    }

    fn quoted_end(&self, start: usize, delimiter: u8) -> Result<usize, ParseError> {
        let bytes = self.input.as_bytes();
        for end in start + 1..bytes.len() {
            if newline(bytes[end]) {
                break;
            }
            if bytes[end] == delimiter && bytes.get(end + 1).is_none_or(|byte| whitespace(*byte)) {
                return Ok(end + 1);
            }
        }
        Err(error(start, "Unterminated quoted CIF value"))
    }

    fn text_field_end(&self, start: usize) -> Result<usize, ParseError> {
        let bytes = self.input.as_bytes();
        for end in start + 1..bytes.len() {
            if bytes[end] == b';' && newline(bytes[end - 1]) {
                if bytes.get(end + 1).is_none_or(|byte| whitespace(*byte)) {
                    return Ok(end + 1);
                }
                return Err(error(end, "CIF text field delimiter requires whitespace"));
            }
        }
        Err(error(start, "Unterminated CIF text field"))
    }

    fn read_loop_values(
        &mut self,
        lookahead: &mut Option<Token<'a>>,
        mut visit: impl FnMut(&'a str),
    ) -> Result<usize, ParseError> {
        let mut count = 0;
        while let Some(value) = lookahead.filter(|next| next.kind == Kind::Value) {
            visit(value.text);
            count += 1;
            *lookahead = self.next()?;
        }
        Ok(count)
    }
}

fn has_prefix(text: &str, prefix: &str) -> bool {
    text.as_bytes()
        .get(..prefix.len())
        .is_some_and(|start| start.eq_ignore_ascii_case(prefix.as_bytes()))
}

fn bare_kind(text: &str, offset: usize) -> Result<Kind, ParseError> {
    if has_prefix(text, "data_") {
        return if text.len() > 5 {
            Ok(Kind::Block)
        } else {
            Err(error(offset, "Missing CIF data block name"))
        };
    }
    if has_prefix(text, "save_")
        || text.eq_ignore_ascii_case("global_")
        || text.eq_ignore_ascii_case("stop_")
    {
        return Err(error(offset, "Unsupported CIF data-document directive"));
    }
    if text.eq_ignore_ascii_case("loop_") {
        return Ok(Kind::Loop);
    }
    if text.starts_with('_') {
        return if text.len() > 1 {
            Ok(Kind::Tag)
        } else {
            Err(error(offset, "Empty CIF item name"))
        };
    }
    if text.starts_with(['[', ']', '$']) {
        return Err(error(offset, "Reserved prefix in unquoted CIF value"));
    }
    Ok(Kind::Value)
}

fn unique<'a>(
    names: &mut HashSet<Cow<'a, str>>,
    text: &'a str,
    offset: usize,
    reason: &'static str,
) -> Result<(), ParseError> {
    let key = if text.bytes().any(|byte| byte.is_ascii_uppercase()) {
        Cow::Owned(text.to_ascii_lowercase())
    } else {
        Cow::Borrowed(text)
    };
    if names.insert(key) {
        Ok(())
    } else {
        Err(error(offset, reason))
    }
}

pub fn parse(input: &str) -> Result<Document<&str>, ParseError> {
    parse_matching(input, |_| true)
}

pub fn parse_columns<'a>(input: &'a str, tags: &[String]) -> Result<Document<&'a str>, ParseError> {
    parse_matching(input, |tag| {
        tags.iter().any(|wanted| wanted.eq_ignore_ascii_case(tag))
    })
}

fn parse_matching(
    input: &str,
    matches_tag: impl Fn(&str) -> bool,
) -> Result<Document<&str>, ParseError> {
    if input.starts_with("#\\#CIF_2.0") {
        return Err(error(0, "CIF 2.0 syntax is unsupported"));
    }
    if let Some(offset) = input
        .bytes()
        .position(|byte| byte.is_ascii_control() && !whitespace(byte))
    {
        return Err(error(offset, "Invalid control character in CIF text"));
    }
    let mut lexer = Lexer { input, offset: 0 };
    let mut lookahead = lexer.next()?;
    let mut document = Vec::new();
    let mut block_names = HashSet::new();
    while let Some(block) = lookahead {
        if block.kind != Kind::Block {
            return Err(error(block.offset, "Expected a CIF data block"));
        }
        let name = &block.text[5..];
        unique(
            &mut block_names,
            name,
            block.offset,
            "Duplicate CIF data block",
        )?;
        let mut items = Vec::new();
        let mut tags = HashSet::new();
        lookahead = lexer.next()?;
        while let Some(token) = lookahead.filter(|token| token.kind != Kind::Block) {
            match token.kind {
                Kind::Tag => {
                    unique(&mut tags, token.text, token.offset, "Duplicate CIF item")?;
                    let value = lexer
                        .next()?
                        .filter(|next| next.kind == Kind::Value)
                        .ok_or_else(|| error(token.offset, "Missing CIF item value"))?;
                    if matches_tag(token.text) {
                        items.push((false, vec![token.text], vec![value.text]));
                    }
                    lookahead = lexer.next()?;
                }
                Kind::Loop => {
                    let mut headings = Vec::new();
                    let mut keep_column = Vec::new();
                    let mut values = Vec::new();
                    lookahead = lexer.next()?;
                    while let Some(tag) = lookahead.filter(|next| next.kind == Kind::Tag) {
                        unique(&mut tags, tag.text, tag.offset, "Duplicate CIF item")?;
                        let keep = matches_tag(tag.text);
                        if keep {
                            headings.push(tag.text);
                        }
                        keep_column.push(keep);
                        lookahead = lexer.next()?;
                    }
                    let width = keep_column.len();
                    if width == 0 {
                        return Err(error(token.offset, "Missing CIF loop headings"));
                    }
                    let count = match headings.len() {
                        0 => lexer.read_loop_values(&mut lookahead, |_| {})?,
                        selected if selected == width => {
                            lexer.read_loop_values(&mut lookahead, |value| values.push(value))?
                        }
                        _ => {
                            let mut column = 0;
                            lexer.read_loop_values(&mut lookahead, |value| {
                                if keep_column[column] {
                                    values.push(value);
                                }
                                column += 1;
                                if column == width {
                                    column = 0;
                                }
                            })?
                        }
                    };
                    if count == 0 || count % width != 0 {
                        return Err(error(token.offset, "Incomplete CIF loop rows"));
                    }
                    if !headings.is_empty() {
                        items.push((true, headings, values));
                    }
                }
                _ => return Err(error(token.offset, "Expected a CIF item or loop")),
            }
        }
        document.push((name, items));
    }
    if document.is_empty() {
        return Err(error(0, "Missing CIF data block"));
    }
    Ok(document)
}

fn write_value(text: &mut String, column: &mut usize, value: &str) {
    if value.starts_with(';') && value.contains(['\r', '\n']) {
        if *column != 0 {
            text.push('\n');
        }
        text.push_str(value);
        *column = value.rsplit(['\r', '\n']).next().unwrap_or("").len();
        return;
    }
    if *column != 0 && *column + 1 + value.len() > MAX_OUTPUT_LINE {
        text.push('\n');
        *column = 0;
    }
    // A bare value that starts with a semicolon stays away from column one.
    if *column != 0 || value.starts_with(';') {
        text.push(' ');
        *column += 1;
    }
    *column += value.len();
    text.push_str(value);
}

pub fn write<T: AsRef<str>>(document: &Document<T>) -> Result<String, ParseError> {
    let mut text = String::new();
    for (name, items) in document {
        text.push_str("data_");
        text.push_str(name.as_ref());
        text.push('\n');
        for (is_loop, tags, values) in items {
            if *is_loop {
                if tags.is_empty() || values.is_empty() || values.len() % tags.len() != 0 {
                    return Err(error(text.len(), "Invalid CIF loop dimensions"));
                }
                text.push_str("loop_\n");
                for tag in tags {
                    text.push_str(tag.as_ref());
                    text.push('\n');
                }
                for row in values.chunks_exact(tags.len()) {
                    let mut column = 0;
                    for value in row {
                        write_value(&mut text, &mut column, value.as_ref());
                    }
                    text.push('\n');
                }
            } else {
                let ([tag], [value]) = (tags.as_slice(), values.as_slice()) else {
                    return Err(error(text.len(), "Invalid CIF item dimensions"));
                };
                text.push_str(tag.as_ref());
                let mut column = tag.as_ref().len();
                write_value(&mut text, &mut column, value.as_ref());
                text.push('\n');
            }
            text.push_str("#\n");
        }
    }
    if text
        .split(['\r', '\n'])
        .any(|line| line.len() > MAX_OUTPUT_LINE)
    {
        return Err(error(
            0,
            "CIF output contains a line longer than 2048 bytes",
        ));
    }
    // Validate the complete output before the caller opens a destination. In
    // particular a supplied lexeme must not be reinterpreted as syntax.
    let reopened = parse(&text)?;
    let borrowed: Document<&str> = document
        .iter()
        .map(|(name, items)| {
            let items = items
                .iter()
                .map(|(is_loop, tags, values)| {
                    (
                        *is_loop,
                        tags.iter().map(AsRef::as_ref).collect(),
                        values.iter().map(AsRef::as_ref).collect(),
                    )
                })
                .collect();
            (name.as_ref(), items)
        })
        .collect();
    if reopened != borrowed {
        return Err(error(0, "A CIF name or value has invalid syntax"));
    }
    Ok(text)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn preserving_block_item_and_row_order_and_lexemes() {
        let input = concat!(
            "DATA_First\r\n_tag.value\t'a dog's life' # comment\r\n",
            "LOOP_\r\n_col.a\r\n_col.b\r\n. '?'\r\n'.' ?\r\n",
            "_tag.multiline\r\n; first\r\n #content\r\n;\r\n",
            "data_Second\n_entry.id last#part\n_entry.later ;bare"
        );
        let document = parse(input).unwrap();
        assert_eq!(document[0].0, "First");
        assert_eq!(document[0].1[0].2, ["'a dog's life'"]);
        assert_eq!(document[0].1[1].2, [".", "'?'", "'.'", "?"]);
        assert_eq!(document[0].1[2].2, ["; first\r\n #content\r\n;"]);
        assert_eq!(document[1].1[0].2, ["last#part"]);
        assert_eq!(document[1].1[1].2, [";bare"]);
        let encoded = write(&document).unwrap();
        assert_eq!(parse(&encoded).unwrap(), document);
        assert_eq!(write(&parse(&encoded).unwrap()).unwrap(), encoded);
    }

    #[test]
    fn writing_multiline_values_in_different_loop_columns() {
        let input = "data_test\nloop_\n_a\n_b\n;first\n; other\nnext\n;second\n;\n";
        let document = parse(input).unwrap();
        assert_eq!(
            document[0].1[0].2,
            [";first\n;", "other", "next", ";second\n;"]
        );
        assert_eq!(parse(&write(&document).unwrap()).unwrap(), document);
    }

    #[test]
    fn selecting_columns_without_changing_the_row_or_block_axes() {
        let input = concat!(
            "data_first\n_scalar.id one\n_unused.note x\n",
            "loop_\n_atom.id\n_atom.unknown\n_atom.obs\n",
            "A1 7 '?'\nA2 8 ?\n",
            "data_second\n_unused.id two\n",
        );
        let tags = ["_ATOM.OBS", "_atom.id", "_scalar.id", "_ATOM.ID"].map(str::to_owned);
        assert_eq!(
            parse_columns(input, &tags).unwrap(),
            [
                (
                    "first",
                    vec![
                        (false, vec!["_scalar.id"], vec!["one"]),
                        (
                            true,
                            vec!["_atom.id", "_atom.obs"],
                            vec!["A1", "'?'", "A2", "?"]
                        ),
                    ],
                ),
                ("second", vec![]),
            ]
        );
    }

    #[test]
    fn validating_omitted_items_and_loop_widths() {
        let tags = ["_selected.id".to_owned()];
        let input = "data_test\n_selected.id A\nloop_\n_omitted.a\n_omitted.b\n1\n";
        assert!(parse_columns(input, &tags)
            .unwrap_err()
            .to_string()
            .contains("Incomplete CIF loop rows"));
        let input = "data_test\n_selected.id A\n_omitted.id B\n_OMITTED.id C\n";
        assert!(parse_columns(input, &tags)
            .unwrap_err()
            .to_string()
            .contains("Duplicate CIF item"));
    }

    #[test]
    fn rejecting_truncated_and_unsupported_inputs() {
        for input in [
            "# only comment\n",
            "#\\#CIF_2.0\ndata_test\n_a 1",
            "data_\n_a 1",
            "data_test\n_a",
            "data_test\n_a 'open\n",
            "data_test\n_a\n;open\n",
            "data_test\n_a\n;open\n;invalid\n",
            "data_test\n_a 1\n_A 2\n",
            "data_test\n_a 1\nDATA_TEST\n_b 2\n",
            "data_test\nloop_\n_a\n_b\n1\n",
            "data_test\nloop_\n_a\n",
            "data_test\nsave_reference\n_a 1\nsave_",
            "data_test\n_a [1]\n",
            "data_test\n_a \x00\n",
        ] {
            assert!(parse(input).is_err(), "{input}");
        }
    }

    #[test]
    fn rejecting_writer_arguments_that_change_document_boundaries() {
        for value in ["two tokens", "one #comment", "1\ndata_other", "_tag", ""] {
            let document = vec![("test", vec![(false, vec!["_tag"], vec![value])])];
            assert!(write(&document).is_err(), "{value}");
        }
    }

    #[test]
    fn limiting_physical_lines_without_splitting_values() {
        let first = "a".repeat(MAX_OUTPUT_LINE);
        let second = "b".repeat(MAX_OUTPUT_LINE);
        let document = vec![(
            "test",
            vec![(
                true,
                vec!["_a", "_b"],
                vec![first.as_str(), second.as_str()],
            )],
        )];
        let encoded = write(&document).unwrap();
        assert!(encoded.lines().all(|line| line.len() <= MAX_OUTPUT_LINE));
        assert_eq!(parse(&encoded).unwrap(), document);
        let long_value = format!("{first}c");
        assert!(write(&vec![(
            "test",
            vec![(false, vec!["_a"], vec![long_value.as_str()])]
        )])
        .is_err());
    }
}
