"""Typed DSL exceptions (errors.py) and how the web layer reports them
(generation_errors): GenerationError and the ErrorClassifier.

The contract under test: parsers raise errors.* subclasses of ValueError, and
the API classifies by exception *type* — not by pattern-matching the message
string — so rewording a message can never break its classification.
"""
import pytest

from musicgen import errors
from musicgen.web import generator_api as api
from musicgen.web import generation_errors
from musicgen.web import token_inspect
from musicgen.notes import parse_key_name
from musicgen.percussion.tokens import parse_single_token
from musicgen import chord_tokens


class TestHierarchy:
    def test_all_are_value_errors(self):
        """Every typed error is a ValueError, so existing handlers keep working."""
        for name in errors.__all__:
            assert issubclass(getattr(errors, name), ValueError)

    def test_all_carry_classification(self):
        for name in errors.__all__:
            klass = getattr(errors, name)
            assert isinstance(klass.error_type, str) and klass.error_type
            assert klass.code.startswith("ERR_")


class TestParsersRaiseTypedErrors:
    def test_bad_key_bare_root(self):
        with pytest.raises(errors.InvalidKeyError):
            chord_tokens.key_roots("ostinato", "ZZ")

    def test_bad_key_name(self):
        with pytest.raises(errors.InvalidKeyError):
            parse_key_name("Q#x")

    def test_empty_key_name(self):
        with pytest.raises(errors.EmptyTokenError):
            parse_key_name("   ")

    def test_unknown_recipe(self):
        with pytest.raises(errors.InvalidRecipeError):
            chord_tokens.parse_colon_key_token("C::nosuchrecipe")

    def test_missing_slash_bass(self):
        with pytest.raises(errors.InvalidBassError):
            chord_tokens.parse_colon_key_token("C::maj7/")

    def test_bad_slash_bass(self):
        with pytest.raises(errors.InvalidBassError):
            chord_tokens.parse_colon_key_token("C::maj7/ZZ")

    def test_bad_repetition_count(self):
        with pytest.raises(errors.InvalidRepetitionError):
            chord_tokens.parse_repetition_token("C*abc")

    def test_empty_repetition_base(self):
        with pytest.raises(errors.EmptyTokenError):
            chord_tokens.parse_repetition_token("*3")

    def test_chain_without_bracket(self):
        with pytest.raises(errors.InvalidRepetitionError):
            chord_tokens.parse_chain_repetition("C,G*2")

    def test_empty_chain(self):
        with pytest.raises(errors.EmptyTokenError):
            chord_tokens.parse_chain_repetition("[]*2")

    def test_bad_duration_letter(self):
        with pytest.raises(errors.InvalidDurationError):
            parse_single_token("xk")

    def test_incomplete_perc_token(self):
        with pytest.raises(errors.InvalidDurationError):
            parse_single_token("q")

    def test_unknown_drum_letter(self):
        with pytest.raises(errors.InvalidDrumLetterError):
            parse_single_token("q!")

    def test_empty_perc_token(self):
        with pytest.raises(errors.EmptyTokenError):
            parse_single_token("   ")


class TestClassifyException:
    def test_typed_error_classifies_by_type_not_message(self):
        """Even with a message no regex matches, the type wins."""
        exc = errors.InvalidKeyError("completely reworded message")
        error_type, suggestion, code = generation_errors.classify_exception(exc)
        assert error_type == "invalid_chord"
        assert code == "ERR_CHORD_001"
        assert "note names" in suggestion

    def test_subclass_falls_back_up_the_mro(self):
        """A new subclass without its own registry entry inherits the
        nearest ancestor's suggestion (and its own class attributes)."""

        class CustomKeyError(errors.InvalidKeyError):
            pass

        error_type, suggestion, code = generation_errors.classify_exception(CustomKeyError("x"))
        assert error_type == "invalid_chord"
        assert code == "ERR_CHORD_001"
        assert suggestion

    def test_base_token_syntax_error_gets_generic_suggestion(self):
        error_type, _s, code = generation_errors.classify_exception(
            errors.TokenSyntaxError("Too many ':' sections in 'a:b:c:d'"))
        assert error_type == "invalid_syntax"
        assert code == "ERR_SYNTAX_000"

    def test_untyped_error_falls_back_to_message_matching(self):
        error_type, _s, code = generation_errors.classify_exception(ValueError("Bad key 'Q'"))
        assert error_type == "invalid_chord"
        assert code == "ERR_CHORD_001"

    def test_each_registered_type_maps_to_its_own_fields(self):
        cases = {
            errors.InvalidRecipeError: ("invalid_recipe", "ERR_CHORD_002"),
            errors.InvalidBassError: ("invalid_chord", "ERR_CHORD_003"),
            errors.InvalidDrumLetterError: ("invalid_drum", "ERR_PERC_001"),
            errors.InvalidDurationError: ("invalid_duration", "ERR_DUR_001"),
            errors.InvalidPresetError: ("invalid_preset", "ERR_PRESET_001"),
            errors.InvalidRepetitionError: ("invalid_syntax", "ERR_SYNTAX_001"),
            errors.EmptyTokenError: ("invalid_syntax", "ERR_SYNTAX_002"),
        }
        for klass, (etype, code) in cases.items():
            got_type, got_sugg, got_code = generation_errors.classify_exception(klass("msg"))
            assert got_type == etype, klass
            assert got_code == code, klass
            assert got_sugg, klass


class TestClassifyMessage:
    """The fallback for errors that reach the boundary as bare strings."""

    @pytest.mark.parametrize("message, error_type, code", [
        ("Bad key 'ZZ'", "invalid_chord", "ERR_CHORD_001"),
        ("Unknown chord recipe 'xyz'", "invalid_recipe", "ERR_CHORD_002"),
        ("Chord recipe 'x' has no tones", "invalid_recipe", "ERR_CHORD_002"),
        ("Missing bass note after '/'", "invalid_chord", "ERR_CHORD_003"),
        ("Unknown drum letter '1' in token 'q1'", "invalid_drum", "ERR_PERC_001"),
        ("Bad duration in token '2b'", "invalid_duration", "ERR_DUR_001"),
        ("Incomplete token 'q'", "invalid_duration", "ERR_DUR_001"),
        ("Unknown keys preset 'nope'", "invalid_preset", "ERR_PRESET_001"),
        ("Bad repetition *N", "invalid_syntax", "ERR_SYNTAX_001"),
        ("Empty token", "invalid_syntax", "ERR_SYNTAX_002"),
        ("Empty chain in '[]*2'", "invalid_syntax", "ERR_SYNTAX_002"),
        ("Empty base token in '*4'", "invalid_syntax", "ERR_SYNTAX_002"),
        ("Some random error message", "generation_error", "ERR_GEN_000"),
        ("", "generation_error", "ERR_GEN_000"),
        (None, "generation_error", "ERR_GEN_000"),
    ])
    def test_messages_classify_by_pattern(self, message, error_type, code):
        got_type, suggestion, got_code = generation_errors.classify_error(message)
        assert (got_type, got_code) == (error_type, code)
        assert suggestion

    def test_suggestions_are_actionable(self):
        assert "C, Db, D" in generation_errors.classify_error("Bad key 'ZZ'")[1]
        assert "qb = quarter" in generation_errors.classify_error("Bad duration")[1]

    def test_the_drum_crib_follows_the_active_map(self, monkeypatch):
        monkeypatch.setattr(generation_errors, "get_drum_map", lambda: {"b": 36, "c": 38})
        crib = generation_errors.classify_error("Unknown drum letter 'x'")[1]
        assert "b=kick, c=snare —" in crib

    def test_an_unreadable_drum_map_falls_back_to_the_standard_kit(self, monkeypatch):
        def unreadable():
            raise OSError("gone")
        monkeypatch.setattr(generation_errors, "get_drum_map", unreadable)
        assert "g=hi-hat" in generation_errors.classify_error("Unknown drum letter 'x'")[1]

    def test_the_classifier_class_backs_the_module_functions(self):
        msg = "Bad key 'Q'"
        assert generation_errors.ErrorClassifier().classify_message(msg) == \
            generation_errors.classify_error(msg)


class TestGenerationError:
    def test_a_bare_error_has_the_generic_classification(self):
        # used deep in the engine and for songs/presets: nothing to migrate
        assert generation_errors.GenerationError("went sideways").as_dict() == {
            "error_type": "generation_error", "message": "went sideways",
            "suggestion": "", "code": "ERR_GEN_000"}

    def test_classified_infers_the_fields_from_the_message(self):
        err = generation_errors.classified("Bad key 'ZZ'")
        assert (str(err), err.error_type, err.code) == ("Bad key 'ZZ'", "invalid_chord",
                                                        "ERR_CHORD_001")

    def test_classified_exc_uses_the_type(self):
        err = generation_errors.classified_exc(errors.InvalidRecipeError("anything"))
        assert (str(err), err.error_type, err.code) == ("anything", "invalid_recipe",
                                                        "ERR_CHORD_002")
        assert err.suggestion


class TestApiSurfacesTypedClassification:
    def test_generate_bad_key(self):
        with pytest.raises(generation_errors.GenerationError) as ei:
            api.generate({"keys": "ZZ", "seconds": 4})
        assert ei.value.error_type == "invalid_chord"
        assert ei.value.code == "ERR_CHORD_001"
        assert ei.value.suggestion

    def test_generate_unknown_preset(self):
        with pytest.raises(generation_errors.GenerationError) as ei:
            api.generate({"keys_preset": "no-such-preset", "seconds": 4})
        assert ei.value.error_type == "invalid_preset"
        assert ei.value.code == "ERR_PRESET_001"

    def test_parse_keys_uses_typed_classification(self):
        res = token_inspect.parse_keys("C, ZZ, G")
        assert not res["ok"]
        assert "note names" in res["suggestion"]

    def test_parse_perc_bad_letter_gets_drum_suggestion(self):
        res = token_inspect.parse_perc("qb, q!")
        assert not res["ok"]
        assert "drum letters" in res["suggestion"].lower()

