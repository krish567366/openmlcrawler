"""
NLP utilities for text processing and analysis.
"""

import pandas as pd
import re
from typing import List, Dict, Any, Optional, Union
import logging
from collections import Counter
import nltk
from nltk.corpus import stopwords
from nltk.stem import WordNetLemmatizer, PorterStemmer
from sklearn.feature_extraction.text import TfidfVectorizer

logger = logging.getLogger(__name__)

class TextProcessor:
    """Text processing utilities."""

    def __init__(self, language: str = 'english'):
        self.language = language
        self.stop_words = None
        self.lemmatizer = None
        self.stemmer = None

        # Download required NLTK data
        try:
            nltk.data.find('corpora/stopwords')
        except LookupError:
            nltk.download('stopwords', quiet=True)

        try:
            nltk.data.find('corpora/wordnet')
        except LookupError:
            nltk.download('wordnet', quiet=True)

        self._init_nlp_tools()

    def _init_nlp_tools(self):
        """Initialize NLP tools."""
        try:
            self.stop_words = set(stopwords.words(self.language))
        except:
            self.stop_words = set()

        self.lemmatizer = WordNetLemmatizer()
        self.stemmer = PorterStemmer()

    def detect_language(self, text: str) -> str:
        """
        Simple language detection based on common words.

        Args:
            text: Input text

        Returns:
            Detected language
        """
        # Simple heuristic - can be enhanced with langdetect
        text_lower = text.lower()

        # English indicators
        english_words = ['the', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 'of', 'with', 'by']
        english_count = sum(1 for word in english_words if word in text_lower)

        # Spanish indicators
        spanish_words = ['el', 'la', 'los', 'las', 'y', 'o', 'pero', 'en', 'sobre', 'a', 'para', 'de', 'con', 'por']
        spanish_count = sum(1 for word in spanish_words if word in text_lower)

        # French indicators
        french_words = ['le', 'la', 'les', 'et', 'ou', 'mais', 'dans', 'sur', 'à', 'pour', 'de', 'avec', 'par']
        french_count = sum(1 for word in french_words if word in french_words if word in text_lower)

        counts = {
            'english': english_count,
            'spanish': spanish_count,
            'french': french_count
        }

        return max(counts, key=counts.get)

    def clean_text(self,
                  text: str,
                  lowercase: bool = True,
                  remove_punct: bool = True,
                  remove_numbers: bool = False,
                  remove_stopwords: bool = False,
                  stem: bool = False,
                  lemmatize: bool = False) -> str:
        """
        Clean and preprocess text.

        Args:
            text: Input text
            lowercase: Convert to lowercase
            remove_punct: Remove punctuation
            remove_numbers: Remove numbers
            remove_stopwords: Remove stopwords
            stem: Apply stemming
            lemmatize: Apply lemmatization

        Returns:
            Cleaned text
        """
        if not isinstance(text, str):
            return ""

        # Convert to lowercase
        if lowercase:
            text = text.lower()

        # Remove punctuation
        if remove_punct:
            text = re.sub(r'[^\w\s]', '', text)

        # Remove numbers
        if remove_numbers:
            text = re.sub(r'\d+', '', text)

        # Tokenize
        words = text.split()

        # Remove stopwords
        if remove_stopwords and self.stop_words:
            words = [word for word in words if word not in self.stop_words]

        # Stem or lemmatize
        if stem:
            words = [self.stemmer.stem(word) for word in words]
        elif lemmatize:
            words = [self.lemmatizer.lemmatize(word) for word in words]

        return ' '.join(words)

    def extract_entities(self, text: str) -> Dict[str, List[str]]:
        """
        Simple named entity extraction.

        Args:
            text: Input text

        Returns:
            Dictionary of entity types and their values
        """
        # Simple regex-based extraction (can be enhanced with spaCy)
        entities = {
            'emails': re.findall(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b', text),
            'urls': re.findall(r'http[s]?://(?:[a-zA-Z]|[0-9]|[$-_@.&+]|[!*\\(\\),]|(?:%[0-9a-fA-F][0-9a-fA-F]))+', text),
            'phone_numbers': re.findall(r'\b\d{3}[-.]?\d{3}[-.]?\d{4}\b', text),
            'dates': re.findall(r'\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b', text)
        }

        return entities

    def get_text_stats(self, text: str) -> Dict[str, Any]:
        """
        Get text statistics.

        Args:
            text: Input text

        Returns:
            Dictionary of text statistics
        """
        words = text.split()
        sentences = re.split(r'[.!?]+', text)

        return {
            'char_count': len(text),
            'word_count': len(words),
            'sentence_count': len([s for s in sentences if s.strip()]),
            'avg_word_length': sum(len(word) for word in words) / len(words) if words else 0,
            'unique_words': len(set(words))
        }

    def translate_text(self, text: str, source_lang: str = 'auto', target_lang: str = 'en') -> str:
        """
        Translate text using HuggingFace transformers.

        Args:
            text: Text to translate
            source_lang: Source language
            target_lang: Target language

        Returns:
            Translated text
        """
        try:
            from transformers import pipeline

            # Load translation pipeline
            translator = pipeline(
                "translation",
                model=f"Helsinki-NLP/opus-mt-{source_lang}-{target_lang}"
            )

            result = translator(text)
            return result[0]['translation_text']

        except ImportError:
            logger.warning("HuggingFace transformers not installed. Install with: pip install transformers torch")
            return text
        except Exception as e:
            logger.error(f"Translation failed: {e}")
            return text

    def extract_named_entities(self, text: str) -> Dict[str, List[str]]:
        """
        Extract named entities using HuggingFace NER model.

        Args:
            text: Input text

        Returns:
            Dictionary of entity types and their values
        """
        try:
            from transformers import pipeline

            # Load NER pipeline
            ner_pipeline = pipeline(
                "ner",
                model="dbmdz/bert-large-cased-finetuned-conll03-english",
                aggregation_strategy="simple"
            )

            entities = ner_pipeline(text)

            # Group by entity type
            entity_dict = {}
            for entity in entities:
                entity_type = entity['entity_group']
                if entity_type not in entity_dict:
                    entity_dict[entity_type] = []
                entity_dict[entity_type].append(entity['word'])

            return entity_dict

        except ImportError:
            logger.warning("HuggingFace transformers not installed. Install with: pip install transformers torch")
            return {}
        except Exception as e:
            logger.error(f"NER extraction failed: {e}")
            return {}

    def analyze_sentiment(self, text: str) -> Dict[str, Any]:
        """
        Analyze sentiment of text using HuggingFace.

        Args:
            text: Input text

        Returns:
            Sentiment analysis result
        """
        try:
            from transformers import pipeline

            # Load sentiment analysis pipeline
            sentiment_pipeline = pipeline(
                "sentiment-analysis",
                model="cardiffnlp/twitter-roberta-base-sentiment-latest"
            )

            result = sentiment_pipeline(text)
            return {
                'label': result[0]['label'],
                'score': result[0]['score'],
                'sentiment': 'positive' if result[0]['label'] in ['LABEL_2', 'positive'] else
                            'negative' if result[0]['label'] in ['LABEL_0', 'negative'] else 'neutral'
            }

        except ImportError:
            logger.warning("HuggingFace transformers not installed. Install with: pip install transformers torch")
            return {'label': 'unknown', 'score': 0.0, 'sentiment': 'neutral'}
        except Exception as e:
            logger.error(f"Sentiment analysis failed: {e}")
            return {'label': 'unknown', 'score': 0.0, 'sentiment': 'neutral'}

def process_text_column(df: pd.DataFrame,
                       column: str,
                       **kwargs) -> pd.DataFrame:
    """
    Process a text column in a DataFrame.

    Args:
        df: Input DataFrame
        column: Text column name
        **kwargs: Text processing parameters

    Returns:
        DataFrame with processed text
    """
    processor = TextProcessor()

    df = df.copy()
    df[f"{column}_processed"] = df[column].apply(
        lambda x: processor.clean_text(str(x), **kwargs)
    )

    return df

def extract_text_features(df: pd.DataFrame,
                         text_column: str,
                         max_features: int = 1000) -> pd.DataFrame:
    """
    Extract TF-IDF features from text column.

    Args:
        df: Input DataFrame
        text_column: Text column name
        max_features: Maximum number of features

    Returns:
        DataFrame with text features
    """
    # Clean text first
    processor = TextProcessor()
    cleaned_text = df[text_column].apply(lambda x: processor.clean_text(str(x)))

    # Create TF-IDF features
    vectorizer = TfidfVectorizer(max_features=max_features, stop_words='english')
    tfidf_matrix = vectorizer.fit_transform(cleaned_text)

    # Convert to DataFrame
    feature_names = vectorizer.get_feature_names_out()
    tfidf_df = pd.DataFrame(tfidf_matrix.toarray(), columns=feature_names)

    # Combine with original data
    result_df = pd.concat([df.reset_index(drop=True), tfidf_df], axis=1)

    return result_df

def analyze_text_corpus(texts: List[str]) -> Dict[str, Any]:
    """
    Analyze a corpus of texts.

    Args:
        texts: List of text strings

    Returns:
        Dictionary with corpus analysis
    """
    processor = TextProcessor()

    # Basic stats
    all_text = ' '.join(texts)
    word_freq = Counter(all_text.split())

    # Remove common stopwords for better analysis
    if processor.stop_words:
        word_freq = Counter(word for word, count in word_freq.items() if word not in processor.stop_words)

    # Language detection
    languages = [processor.detect_language(text) for text in texts]
    lang_counts = Counter(languages)

    return {
        'total_texts': len(texts),
        'total_words': len(all_text.split()),
        'unique_words': len(word_freq),
        'most_common_words': word_freq.most_common(20),
        'language_distribution': dict(lang_counts),
        'avg_text_length': sum(len(text) for text in texts) / len(texts)
    }