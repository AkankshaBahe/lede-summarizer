from app.summarizer import ExtractiveSummarizer, split_sentences

ARTICLE = (
    "The city council approved the new bus network on Tuesday after two years of consultation. "
    "The plan cuts eleven routes that carry fewer than forty passengers a day and adds four express "
    "services between the northern suburbs and the hospital district. Councillors said the changes "
    "would save about 2.4 million euros a year, money that will go towards later bus frequency. "
    "Critics of the plan argued that the routes being cut are the only service for older residents "
    "who cannot drive. The council promised a dial-a-ride service for those neighbourhoods starting "
    "in March. The new timetable takes effect in September."
)


def test_splits_on_sentence_endings():
    sentences = split_sentences("One thing happened. Another thing followed! Did a third happen?")
    assert len(sentences) == 3
    assert sentences[0] == "One thing happened."


def test_abbreviations_do_not_end_a_sentence():
    sentences = split_sentences("Dr. Rao met the council, e.g. the transport chair. They agreed.")
    assert len(sentences) == 2


def test_summary_never_exceeds_the_sentence_budget():
    summary = ExtractiveSummarizer().summarize(ARTICLE, max_sentences=2)
    assert summary.sentence_count == 2


def test_summary_keeps_original_sentence_order():
    summary = ExtractiveSummarizer().summarize(ARTICLE, max_sentences=3)
    positions = [ARTICLE.index(sentence) for sentence in summary.sentences]
    assert positions == sorted(positions)


def test_summary_prefers_the_informative_sentence():
    summary = ExtractiveSummarizer().summarize(ARTICLE, max_sentences=2)
    joined = " ".join(summary.sentences)
    # The sentence with the concrete numbers is the one carrying the story.
    assert "2.4 million euros" in joined or "eleven routes" in joined


def test_short_text_is_returned_whole():
    text = "One short sentence. And another."
    summary = ExtractiveSummarizer().summarize(text, max_sentences=5)
    assert summary.text == text
    assert summary.compression == 1.0


def test_output_is_deterministic():
    first = ExtractiveSummarizer().summarize(ARTICLE, max_sentences=3)
    second = ExtractiveSummarizer().summarize(ARTICLE, max_sentences=3)
    assert first.text == second.text


def test_compression_is_a_fraction():
    summary = ExtractiveSummarizer().summarize(ARTICLE, max_sentences=2)
    assert 0 < summary.compression < 1
