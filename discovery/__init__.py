"""
ATS Discovery Subsystem

Provides automated discovery of companies using Ashby ATS.
Reuses existing infrastructure for embeddings, filtering, and registry management.
"""

from discovery.ashby_discovery import AshbyDiscoveryEngine

__all__ = ["AshbyDiscoveryEngine"]
