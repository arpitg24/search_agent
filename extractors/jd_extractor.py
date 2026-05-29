from bs4 import BeautifulSoup


class JDExtractor:

    # ============================================
    # MAIN EXTRACTION FUNCTION
    # ============================================

    def extract(self, html: str) -> str:

        if not html:
            return ""

        soup = BeautifulSoup(html, "lxml")

        # remove noisy tags
        for tag in soup(
            [
                "script",
                "style",
                "noscript",
                "svg",
                "img",
            ]
        ):
            tag.decompose()

        text = soup.get_text(separator=" ", strip=True)

        return self._clean_text(text)

    # ============================================
    # CLEAN TEXT
    # ============================================

    def _clean_text(self, text: str) -> str:

        return " ".join(text.split())
