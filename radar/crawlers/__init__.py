"""Crawlers for each content type: blog, news, social, paper."""

from radar.crawlers.base import BaseCrawler
from radar.crawlers.rss_blog import BlogCrawler
from radar.crawlers.rss_news import NewsCrawler
from radar.crawlers.social import SocialCrawler
from radar.crawlers.paper import PaperCrawler

__all__ = ["BaseCrawler", "BlogCrawler", "NewsCrawler", "SocialCrawler", "PaperCrawler"]
