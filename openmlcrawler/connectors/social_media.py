"""
Social media data connectors for Twitter/X, Reddit, Facebook, and other platforms.
"""

import pandas as pd
import requests
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List, Union
import logging
import time
import json

logger = logging.getLogger(__name__)

class TwitterConnector:
    """Connector for Twitter/X API v2."""

    BASE_URL = "https://api.twitter.com/2"

    def __init__(self, bearer_token: Optional[str] = None):
        """
        Initialize Twitter connector.

        Args:
            bearer_token: Twitter API Bearer Token
        """
        self.bearer_token = bearer_token
        self.session = requests.Session()
        if bearer_token:
            self.session.headers.update({
                "Authorization": f"Bearer {bearer_token}",
                "User-Agent": "OpenMLCrawler/1.0"
            })

    def search_tweets(self,
                     query: str,
                     max_results: int = 100,
                     start_time: Optional[str] = None,
                     end_time: Optional[str] = None,
                     tweet_fields: Optional[List[str]] = None) -> pd.DataFrame:
        """
        Search for tweets using Twitter API v2.

        Args:
            query: Search query
            max_results: Maximum number of tweets to retrieve (10-100)
            start_time: Start time in ISO 8601 format
            end_time: End time in ISO 8601 format
            tweet_fields: Additional tweet fields to include

        Returns:
            DataFrame with tweet data
        """
        if not self.bearer_token:
            logger.warning("No bearer token provided. Using mock data for demonstration.")
            return self._get_mock_twitter_data(query, max_results)

        if tweet_fields is None:
            tweet_fields = [
                "created_at", "public_metrics", "author_id",
                "context_annotations", "entities", "lang"
            ]

        endpoint = f"{self.BASE_URL}/tweets/search/recent"
        params = {
            "query": query,
            "max_results": min(max_results, 100),
            "tweet.fields": ",".join(tweet_fields)
        }

        if start_time:
            params["start_time"] = start_time
        if end_time:
            params["end_time"] = end_time

        try:
            response = self.session.get(endpoint, params=params)
            response.raise_for_status()
            data = response.json()

            if 'data' not in data:
                logger.warning("No tweets found for query")
                return pd.DataFrame()

            tweets = []
            for tweet in data['data']:
                tweet_data = {
                    'tweet_id': tweet['id'],
                    'text': tweet['text'],
                    'created_at': tweet['created_at'],
                    'author_id': tweet['author_id'],
                    'lang': tweet.get('lang', 'unknown'),
                    'retweet_count': tweet.get('public_metrics', {}).get('retweet_count', 0),
                    'like_count': tweet.get('public_metrics', {}).get('like_count', 0),
                    'reply_count': tweet.get('public_metrics', {}).get('reply_count', 0),
                    'quote_count': tweet.get('public_metrics', {}).get('quote_count', 0)
                }
                tweets.append(tweet_data)

            df = pd.DataFrame(tweets)
            df['created_at'] = pd.to_datetime(df['created_at'])
            logger.info(f"Retrieved {len(df)} tweets for query: {query}")
            return df

        except Exception as e:
            logger.error(f"Error fetching tweets: {e}")
            return pd.DataFrame()

    def _get_mock_twitter_data(self, query: str, max_results: int) -> pd.DataFrame:
        """Generate mock Twitter data for demonstration."""
        tweets = []
        for i in range(min(max_results, 50)):
            tweets.append({
                'tweet_id': f'mock_{i}',
                'text': f"Mock tweet about {query} #{i}",
                'created_at': datetime.now() - timedelta(hours=i),
                'author_id': f'user_{i}',
                'lang': 'en',
                'retweet_count': i * 10,
                'like_count': i * 5,
                'reply_count': i * 2,
                'quote_count': i
            })

        return pd.DataFrame(tweets)


class RedditConnector:
    """Connector for Reddit API."""

    BASE_URL = "https://www.reddit.com"
    OAUTH_URL = "https://oauth.reddit.com"

    def __init__(self,
                 client_id: Optional[str] = None,
                 client_secret: Optional[str] = None,
                 user_agent: str = "OpenMLCrawler/1.0"):
        """
        Initialize Reddit connector.

        Args:
            client_id: Reddit API client ID
            client_secret: Reddit API client secret
            user_agent: User agent string
        """
        self.client_id = client_id
        self.client_secret = client_secret
        self.user_agent = user_agent
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": user_agent})
        self.access_token = None

    def _authenticate(self):
        """Authenticate with Reddit API."""
        if not self.client_id or not self.client_secret:
            return False

        try:
            auth = requests.auth.HTTPBasicAuth(self.client_id, self.client_secret)
            data = {'grant_type': 'client_credentials'}
            headers = {'User-Agent': self.user_agent}

            response = requests.post(f"{self.BASE_URL}/api/v1/access_token",
                                   auth=auth, data=data, headers=headers)
            response.raise_for_status()

            token_data = response.json()
            self.access_token = token_data.get('access_token')

            if self.access_token:
                self.session.headers.update({
                    "Authorization": f"bearer {self.access_token}"
                })
                return True
        except Exception as e:
            logger.error(f"Reddit authentication failed: {e}")

        return False

    def get_subreddit_posts(self,
                           subreddit: str,
                           limit: int = 100,
                           time_filter: str = "day",
                           sort: str = "hot") -> pd.DataFrame:
        """
        Get posts from a subreddit.

        Args:
            subreddit: Subreddit name (without r/)
            limit: Number of posts to retrieve
            time_filter: Time filter (hour, day, week, month, year, all)
            sort: Sort order (hot, new, top, rising)

        Returns:
            DataFrame with post data
        """
        if not self.client_id:
            logger.warning("No Reddit API credentials provided. Using mock data.")
            return self._get_mock_reddit_data(subreddit, limit)

        if not self.access_token and not self._authenticate():
            logger.warning("Reddit authentication failed. Using mock data.")
            return self._get_mock_reddit_data(subreddit, limit)

        endpoint = f"{self.OAUTH_URL}/r/{subreddit}/{sort}"
        params = {
            "limit": min(limit, 100),
            "t": time_filter
        }

        try:
            response = self.session.get(endpoint, params=params)
            response.raise_for_status()
            data = response.json()

            posts = []
            for post in data['data']['children']:
                post_data = post['data']
                posts.append({
                    'post_id': post_data['id'],
                    'title': post_data['title'],
                    'selftext': post_data.get('selftext', ''),
                    'score': post_data['score'],
                    'upvote_ratio': post_data['upvote_ratio'],
                    'num_comments': post_data['num_comments'],
                    'created_utc': datetime.fromtimestamp(post_data['created_utc']),
                    'author': post_data.get('author', '[deleted]'),
                    'subreddit': post_data['subreddit'],
                    'url': post_data['url'],
                    'is_self': post_data['is_self'],
                    'over_18': post_data['over_18']
                })

            df = pd.DataFrame(posts)
            logger.info(f"Retrieved {len(df)} posts from r/{subreddit}")
            return df

        except Exception as e:
            logger.error(f"Error fetching Reddit posts: {e}")
            return pd.DataFrame()

    def _get_mock_reddit_data(self, subreddit: str, limit: int) -> pd.DataFrame:
        """Generate mock Reddit data for demonstration."""
        posts = []
        for i in range(min(limit, 50)):
            posts.append({
                'post_id': f'mock_{i}',
                'title': f"Mock post about {subreddit} #{i}",
                'selftext': f"This is mock content for post {i}",
                'score': i * 10,
                'upvote_ratio': 0.8 + (i % 5) * 0.05,
                'num_comments': i * 3,
                'created_utc': datetime.now() - timedelta(hours=i),
                'author': f'user_{i}',
                'subreddit': subreddit,
                'url': f"https://reddit.com/r/{subreddit}/mock_{i}",
                'is_self': True,
                'over_18': False
            })

        return pd.DataFrame(posts)


class FacebookConnector:
    """Connector for Facebook Graph API."""

    BASE_URL = "https://graph.facebook.com/v18.0"

    def __init__(self, access_token: Optional[str] = None):
        """
        Initialize Facebook connector.

        Args:
            access_token: Facebook API access token
        """
        self.access_token = access_token
        self.session = requests.Session()
        if access_token:
            self.session.params = {"access_token": access_token}

    def get_page_posts(self,
                      page_id: str,
                      limit: int = 100,
                      fields: Optional[List[str]] = None) -> pd.DataFrame:
        """
        Get posts from a Facebook page.

        Args:
            page_id: Facebook page ID
            limit: Number of posts to retrieve
            fields: Fields to include in response

        Returns:
            DataFrame with post data
        """
        if not self.access_token:
            logger.warning("No Facebook access token provided. Using mock data.")
            return self._get_mock_facebook_data(page_id, limit)

        if fields is None:
            fields = [
                "id", "message", "created_time", "likes.summary(true)",
                "comments.summary(true)", "shares", "type", "link"
            ]

        endpoint = f"{self.BASE_URL}/{page_id}/posts"
        params = {
            "fields": ",".join(fields),
            "limit": min(limit, 100)
        }

        try:
            response = self.session.get(endpoint, params=params)
            response.raise_for_status()
            data = response.json()

            if 'data' not in data:
                logger.warning("No posts found for page")
                return pd.DataFrame()

            posts = []
            for post in data['data']:
                post_data = {
                    'post_id': post['id'],
                    'message': post.get('message', ''),
                    'created_time': post['created_time'],
                    'type': post.get('type', 'status'),
                    'link': post.get('link', ''),
                    'like_count': post.get('likes', {}).get('summary', {}).get('total_count', 0),
                    'comment_count': post.get('comments', {}).get('summary', {}).get('total_count', 0),
                    'share_count': post.get('shares', {}).get('count', 0)
                }
                posts.append(post_data)

            df = pd.DataFrame(posts)
            df['created_time'] = pd.to_datetime(df['created_time'])
            logger.info(f"Retrieved {len(df)} posts from Facebook page {page_id}")
            return df

        except Exception as e:
            logger.error(f"Error fetching Facebook posts: {e}")
            return pd.DataFrame()

    def _get_mock_facebook_data(self, page_id: str, limit: int) -> pd.DataFrame:
        """Generate mock Facebook data for demonstration."""
        posts = []
        for i in range(min(limit, 50)):
            posts.append({
                'post_id': f'mock_{i}',
                'message': f"Mock Facebook post from {page_id} #{i}",
                'created_time': datetime.now() - timedelta(hours=i),
                'type': 'status',
                'link': '',
                'like_count': i * 20,
                'comment_count': i * 5,
                'share_count': i * 2
            })

        return pd.DataFrame(posts)


# Convenience functions for easy access

def load_twitter_dataset(query: str, bearer_token: Optional[str] = None, **kwargs) -> pd.DataFrame:
    """
    Load Twitter dataset.

    Args:
        query: Search query
        bearer_token: Twitter API bearer token
        **kwargs: Additional parameters

    Returns:
        DataFrame with tweet data
    """
    connector = TwitterConnector(bearer_token)
    return connector.search_tweets(query, **kwargs)


def load_reddit_dataset(subreddit: str,
                       client_id: Optional[str] = None,
                       client_secret: Optional[str] = None,
                       **kwargs) -> pd.DataFrame:
    """
    Load Reddit dataset.

    Args:
        subreddit: Subreddit name
        client_id: Reddit API client ID
        client_secret: Reddit API client secret
        **kwargs: Additional parameters

    Returns:
        DataFrame with Reddit post data
    """
    connector = RedditConnector(client_id, client_secret)
    return connector.get_subreddit_posts(subreddit, **kwargs)


def load_facebook_dataset(page_id: str, access_token: Optional[str] = None, **kwargs) -> pd.DataFrame:
    """
    Load Facebook dataset.

    Args:
        page_id: Facebook page ID
        access_token: Facebook API access token
        **kwargs: Additional parameters

    Returns:
        DataFrame with Facebook post data
    """
    connector = FacebookConnector(access_token)
    return connector.get_page_posts(page_id, **kwargs)