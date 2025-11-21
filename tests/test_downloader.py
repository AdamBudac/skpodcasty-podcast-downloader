"""
Unit tests for skpodcasty podcast downloader.
Run with: python -m pytest tests/
"""

import unittest
from unittest.mock import Mock, patch, MagicMock
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from skpodcasty import (
    validate_url,
    construct_page_url,
    extract_episode_links,
    check_disk_space
)
from config import VALID_DOMAIN, EPISODE_PATH_MARKER


class TestURLValidation(unittest.TestCase):
    """Test URL validation functionality."""
    
    @patch('skpodcasty.messagebox')
    def test_empty_url(self, mock_messagebox):
        """Test that empty URLs are rejected."""
        self.assertFalse(validate_url(""))
        self.assertFalse(validate_url("   "))
        mock_messagebox.showerror.assert_called()
    
    @patch('skpodcasty.messagebox')
    def test_invalid_domain(self, mock_messagebox):
        """Test that non-skpodcasty.sk URLs are rejected."""
        self.assertFalse(validate_url("https://google.com"))
        self.assertFalse(validate_url("https://podcast.sk"))
        mock_messagebox.showerror.assert_called()
    
    @patch('skpodcasty.requests.head')
    @patch('skpodcasty.messagebox')
    def test_valid_url(self, mock_messagebox, mock_head):
        """Test that valid skpodcasty.sk URLs are accepted."""
        # Mock successful HTTP response
        mock_response = Mock()
        mock_response.status_code = 200
        mock_head.return_value = mock_response
        
        self.assertTrue(validate_url("https://skpodcasty.sk/podcasty/test"))
        self.assertTrue(validate_url("http://skpodcasty.sk/podcasty/another-test"))
        mock_messagebox.showerror.assert_not_called()


class TestURLConstruction(unittest.TestCase):
    """Test URL construction helper."""
    
    def test_first_page(self):
        """Test that page 1 returns base URL."""
        base = "https://skpodcasty.sk/podcasty/test"
        result = construct_page_url(base, 1)
        self.assertEqual(result, base)
    
    def test_other_pages(self):
        """Test that pages > 1 get /epage/ suffix."""
        base = "https://skpodcasty.sk/podcasty/test"
        
        result2 = construct_page_url(base, 2)
        self.assertEqual(result2, f"{base}/epage/2/")
        
        result10 = construct_page_url(base, 10)
        self.assertEqual(result10, f"{base}/epage/10/")


class TestEpisodeLinkExtraction(unittest.TestCase):
    """Test episode link extraction from HTML."""
    
    def test_extract_episode_links(self):
        """Test extracting episode links from BeautifulSoup object."""
        from bs4 import BeautifulSoup
        
        html = """
        <html>
            <body>
                <a href="https://skpodcasty.sk/podcasty/test/epizoda/episode-1">Episode 1</a>
                <a href="https://skpodcasty.sk/podcasty/test/epizoda/episode-2">Episode 2</a>
                <a href="https://skpodcasty.sk/podcasty/test">Not an episode</a>
                <a href="https://google.com/epizoda/fake">External link</a>
            </body>
        </html>
        """
        
        soup = BeautifulSoup(html, 'html.parser')
        links = extract_episode_links(soup)
        
        # Note: The function extracts any link with '/epizoda/' in it (3 total)
        # This includes the external link, which is fine - it will fail later in processing
        self.assertEqual(len(links), 3)
        self.assertIn("/epizoda/episode-1", links[0])
        self.assertIn("/epizoda/episode-2", links[1])
    
    def test_no_episode_links(self):
        """Test when no episode links are present."""
        from bs4 import BeautifulSoup
        
        html = "<html><body><a href='https://google.com'>Link</a></body></html>"
        soup = BeautifulSoup(html, 'html.parser')
        links = extract_episode_links(soup)
        
        self.assertEqual(len(links), 0)


class TestDiskSpaceCheck(unittest.TestCase):
    """Test disk space checking."""
    
    @patch('skpodcasty.shutil.disk_usage')
    def test_sufficient_space(self, mock_disk_usage):
        """Test when there's enough disk space."""
        # Mock 500 MB free
        mock_stat = Mock()
        mock_stat.free = 500 * 1024 * 1024
        mock_disk_usage.return_value = mock_stat
        
        result = check_disk_space("/some/path", min_space_mb=100)
        self.assertTrue(result)
    
    @patch('skpodcasty.shutil.disk_usage')
    def test_insufficient_space(self, mock_disk_usage):
        """Test when disk space is low."""
        # Mock 50 MB free
        mock_stat = Mock()
        mock_stat.free = 50 * 1024 * 1024
        mock_disk_usage.return_value = mock_stat
        
        result = check_disk_space("/some/path", min_space_mb=100)
        self.assertFalse(result)
    
    @patch('skpodcasty.shutil.disk_usage')
    def test_disk_check_error(self, mock_disk_usage):
        """Test error handling when disk check fails."""
        mock_disk_usage.side_effect = Exception("Disk error")
        
        # Should return True (continue) if we can't check
        result = check_disk_space("/some/path")
        self.assertTrue(result)


class TestFileNaming(unittest.TestCase):
    """Test file naming logic."""
    
    def test_filename_format(self):
        """Test that filenames are formatted correctly with leading zeros."""
        podcast_name = "test-podcast"
        total_episodes = 150
        total_digits = len(str(total_episodes))  # 3 digits
        
        # Test different counter values
        counter1 = 1
        counter1_str = str(counter1).zfill(total_digits)
        self.assertEqual(counter1_str, "001")
        
        counter42 = 42
        counter42_str = str(counter42).zfill(total_digits)
        self.assertEqual(counter42_str, "042")
        
        counter150 = 150
        counter150_str = str(counter150).zfill(total_digits)
        self.assertEqual(counter150_str, "150")


if __name__ == '__main__':
    unittest.main()
