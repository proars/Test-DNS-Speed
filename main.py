#!/usr/bin/env python3
"""
DNS Resolver Speed Test Tool
Tests the response time of multiple DNS resolvers against popular domains.
"""

import dns.resolver
import time
import concurrent.futures
import json
import argparse
from typing import Dict, List, Optional, Tuple, Set, NamedTuple
from dataclasses import dataclass
from datetime import datetime
import os
import sys
from statistics import mean, median, stdev
import logging
import ipaddress
from textwrap import fill
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.ticker import MaxNLocator, PercentFormatter
from pathlib import Path
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TimeElapsedColumn

# Configuration
DEFAULT_TIMEOUT = 1.0  # seconds for each query
DEFAULT_MAX_RETRIES = 1  # Only retry once
DEFAULT_MAX_WORKERS = 10  # for parallel processing
DEFAULT_MAX_CONSECUTIVE_FAILURES = 3  # Number of consecutive test runs with no successful queries before dropping a resolver
DEFAULT_MIN_SUCCESS_RATE = 0.5  # Minimum success rate (50%) to consider a resolver healthy
DEFAULT_QUICK_FAIL_THRESHOLD = 3  # Number of quick consecutive timeouts before skipping remaining domains
CONFIG_FILE = "config.json"  # Configuration file for DNS resolvers and domains
HISTORY_FILE = "dns_test_history.json"  # File to store test history
LOG_FILE = "dns_test.log"  # File to store detailed logs
STATS_FILE = "dns_stats.json"  # File to store historical statistics
CHARTS_DIR = "charts"  # Directory for storing chart images

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler(sys.stdout)
    ]
)

class DNSResult(NamedTuple):
    """Stores the result of a DNS query."""
    response_time: Optional[float]
    error: Optional[str]
    timestamp: datetime

@dataclass
class Config:
    """Configuration settings for DNS testing."""
    timeout: float = DEFAULT_TIMEOUT
    max_retries: int = DEFAULT_MAX_RETRIES
    max_workers: int = DEFAULT_MAX_WORKERS
    max_consecutive_failures: int = DEFAULT_MAX_CONSECUTIVE_FAILURES
    min_success_rate: float = DEFAULT_MIN_SUCCESS_RATE
    quick_fail_threshold: int = DEFAULT_QUICK_FAIL_THRESHOLD  # Number of quick failures before giving up

@dataclass
class DNSResolver:
    """Represents a DNS resolver with its description and statistics."""
    ip: str
    description: str
    success_rate: float = 1.0
    avg_response_time: float = 0.0
    last_checked: Optional[datetime] = None
    total_queries: int = 0
    successful_queries: int = 0

@dataclass
class Statistics:
    """Statistics for a DNS resolver's performance."""
    min_time: float
    max_time: float
    avg_time: float
    median_time: float
    std_dev: float
    success_rate: float
    total_queries: int
    timestamp: datetime

    @classmethod
    def from_results(cls, results: List[DNSResult]) -> 'Statistics':
        """Create Statistics from a list of DNS results."""
        valid_times = [r.response_time for r in results if r.response_time is not None]
        if not valid_times:
            return cls(0, 0, 0, 0, 0, 0, len(results), datetime.now())
        
        return cls(
            min_time=min(valid_times),
            max_time=max(valid_times),
            avg_time=mean(valid_times),
            median_time=median(valid_times),
            std_dev=stdev(valid_times) if len(valid_times) > 1 else 0,
            success_rate=len(valid_times) / len(results),
            total_queries=len(results),
            timestamp=datetime.now()
        )

# Default DNS resolvers (used if config file is missing)
DEFAULT_DNS_RESOLVERS = [
    DNSResolver('8.8.8.8', 'Google Public DNS'),
    DNSResolver('1.1.1.1', 'Cloudflare DNS'),
    DNSResolver('9.9.9.9', 'Quad9 DNS'),
    DNSResolver('208.67.222.222', 'OpenDNS'),
]

# Default domains for testing (used if config file is missing)
DEFAULT_TEST_DOMAINS = [
    "example.com", "google.com", "amazon.com", "apple.com", "microsoft.com",
    "facebook.com", "yahoo.com", "wikipedia.org", "github.com", "stackoverflow.com",
    "netflix.com", "reddit.com", "linkedin.com", "bing.com", "quora.com",
    "twitter.com", "instagram.com", "nytimes.com", "cnn.com", "bbc.com",
    "whatsapp.com", "tiktok.com", "paypal.com", "ebay.com", "adobe.com",
    "dropbox.com", "cloudflare.com", "spotify.com", "pinterest.com", "zoom.us",
    "salesforce.com", "wordpress.com", "medium.com", "bitbucket.org", "archive.org",
    "live.com", "msn.com", "weebly.com", "mozilla.org", "oracle.com",
    "booking.com", "airbnb.com", "twitch.tv", "imgur.com", "duckduckgo.com",
    "ikea.com", "hulu.com", "bloomberg.com", "forbes.com", "telegram.org"
]

# These will be populated from config file
DNS_RESOLVERS = []
TEST_DOMAINS = []

def test_resolver_speed(resolver: DNSResolver, domain: str, config: Config) -> DNSResult:
    """
    Test the speed of a single DNS query.
    
    Args:
        resolver: DNSResolver object containing IP and description
        domain: Domain name to resolve
        config: Configuration settings
        
    Returns:
        DNSResult containing response time and error information
    """
    dns_resolver = dns.resolver.Resolver()
    dns_resolver.nameservers = [resolver.ip]
    dns_resolver.timeout = config.timeout
    dns_resolver.lifetime = config.timeout
    
    for attempt in range(config.max_retries + 1):
        try:
            start_time = time.time()
            dns_resolver.resolve(domain, "A")
            end_time = time.time()
            return DNSResult(
                response_time=(end_time - start_time) * 1000,  # Convert to milliseconds
                error=None,
                timestamp=datetime.now()
            )
        except (dns.resolver.NXDOMAIN, dns.resolver.NoAnswer) as e:
            return DNSResult(None, str(e), datetime.now())
        except (dns.resolver.Timeout, dns.exception.Timeout) as e:
            if attempt == config.max_retries:
                return DNSResult(None, f"Timeout after {config.max_retries} retries", datetime.now())
            continue
        except Exception as e:
            error_msg = f"Error testing {resolver.ip} with {domain}: {str(e)}"
            logging.error(error_msg)
            return DNSResult(None, error_msg, datetime.now())

# Removing duplicate function definition

def validate_ip_address(ip: str) -> bool:
    """Validate if a string is a valid IP address."""
    try:
        ipaddress.ip_address(ip)
        return True
    except ValueError:
        return False

def load_config(config_path: str = CONFIG_FILE) -> Tuple[List[DNSResolver], List[str], Config]:
    """Load configuration from a JSON config file (config.json by default)."""
    if not os.path.exists(config_path):
        logging.warning(f"Config file {config_path} not found. Using default values.")
        return DEFAULT_DNS_RESOLVERS, DEFAULT_TEST_DOMAINS, Config()
    
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config_data = json.load(f)
        
        # Load DNS resolvers
        resolvers = []
        for resolver_data in config_data.get('dns_resolvers', []):
            if not resolver_data.get('enabled', True):
                continue
            
            ip = resolver_data.get('ip', '').strip()
            description = resolver_data.get('description', 'Unknown')
            
            # Validate IP address
            if not validate_ip_address(ip):
                logging.warning(f"Invalid IP address in config: {ip}. Skipping.")
                continue
            
            resolvers.append(DNSResolver(ip, description))
        
        # Load test domains
        domains = config_data.get('test_domains', DEFAULT_TEST_DOMAINS)
        
        # Load settings
        settings = config_data.get('settings', {})
        config = Config(
            timeout=settings.get('timeout', DEFAULT_TIMEOUT),
            max_retries=settings.get('max_retries', DEFAULT_MAX_RETRIES),
            max_workers=settings.get('max_workers', DEFAULT_MAX_WORKERS),
            max_consecutive_failures=settings.get('max_consecutive_failures', DEFAULT_MAX_CONSECUTIVE_FAILURES),
            min_success_rate=settings.get('min_success_rate', DEFAULT_MIN_SUCCESS_RATE),
            quick_fail_threshold=settings.get('quick_fail_threshold', DEFAULT_QUICK_FAIL_THRESHOLD)
        )
        
        if not resolvers:
            logging.warning("No valid DNS resolvers found in config. Using defaults.")
            resolvers = DEFAULT_DNS_RESOLVERS
        
        if not domains:
            logging.warning("No test domains found in config. Using defaults.")
            domains = DEFAULT_TEST_DOMAINS
        
        logging.info(f"Loaded {len(resolvers)} DNS resolvers and {len(domains)} test domains from config.")
        return resolvers, domains, config
        
    except json.JSONDecodeError as e:
        logging.error(f"Error parsing config file: {e}. Using default values.")
        return DEFAULT_DNS_RESOLVERS, DEFAULT_TEST_DOMAINS, Config()
    except Exception as e:
        logging.error(f"Error loading config file: {e}. Using default values.")
        return DEFAULT_DNS_RESOLVERS, DEFAULT_TEST_DOMAINS, Config()

def load_test_history() -> Dict[str, int]:
    """Load the test history from file."""
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, 'r') as f:
                return json.load(f)
        except json.JSONDecodeError:
            return {}
    return {}

def save_test_history(history: Dict[str, int]) -> None:
    """Save the test history to file."""
    with open(HISTORY_FILE, 'w') as f:
        json.dump(history, f, indent=2)

def load_stats_history() -> Dict:
    """Load historical statistics from file."""
    if os.path.exists(STATS_FILE):
        try:
            with open(STATS_FILE, 'r') as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            return {"test_runs": []}
    return {"test_runs": []}

def save_stats_history(stats_data: Dict) -> None:
    """Save historical statistics to file."""
    with open(STATS_FILE, 'w') as f:
        json.dump(stats_data, f, indent=2)

def add_test_run_to_history(resolver_stats: Dict[str, Statistics]) -> None:
    """Add current test run statistics to history."""
    stats_history = load_stats_history()
    
    test_run = {
        "timestamp": datetime.now().isoformat(),
        "resolvers": {}
    }
    
    for ip, stats in resolver_stats.items():
        resolver = next((r for r in DNS_RESOLVERS if r.ip == ip), None)
        if resolver:
            test_run["resolvers"][ip] = {
                "description": resolver.description,
                "avg_time": stats.avg_time,
                "min_time": stats.min_time,
                "max_time": stats.max_time,
                "success_rate": stats.success_rate,
                "total_queries": stats.total_queries
            }
    
    stats_history["test_runs"].append(test_run)
    
    # Keep only last 100 test runs to avoid file bloat
    if len(stats_history["test_runs"]) > 100:
        stats_history["test_runs"] = stats_history["test_runs"][-100:]
    
    save_stats_history(stats_history)
    logging.info(f"Saved test run statistics. Total runs in history: {len(stats_history['test_runs'])}")

def create_performance_chart(resolver_ip: str, output_path: Optional[str] = None) -> Optional[str]:
    """Create a performance chart for a specific resolver."""
    stats_history = load_stats_history()
    
    if not stats_history.get("test_runs"):
        logging.warning("No historical data available for charts")
        return None
    
    # Extract data for this resolver
    timestamps = []
    avg_times = []
    min_times = []
    max_times = []
    success_rates = []
    
    resolver_name = None
    for run in stats_history["test_runs"]:
        if resolver_ip in run["resolvers"]:
            resolver_data = run["resolvers"][resolver_ip]
            timestamps.append(datetime.fromisoformat(run["timestamp"]))
            has_response = resolver_data["success_rate"] > 0
            avg_times.append(resolver_data["avg_time"] if has_response else float('nan'))
            min_times.append(resolver_data["min_time"] if has_response else float('nan'))
            max_times.append(resolver_data["max_time"] if has_response else float('nan'))
            success_rates.append(resolver_data["success_rate"] * 100)
            if not resolver_name:
                resolver_name = resolver_data["description"]
    
    if not timestamps:
        logging.warning(f"No data found for resolver {resolver_ip}")
        return None
    
    # Create figure with two subplots
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(11, 7), sharex=True, layout='constrained')
    fig.suptitle(fill(f'DNS Performance History: {resolver_name} ({resolver_ip})', width=70),
                 fontsize=14, fontweight='bold', parse_math=False)
    
    # Plot 1: Response times
    ax1.plot(timestamps, avg_times, marker='o', linewidth=2, label='Average', color='#2E86AB')
    ax1.fill_between(timestamps, min_times, max_times, alpha=0.3, color='#A23B72', label='Min-Max Range')
    ax1.set_ylabel('Response Time (ms)', fontsize=11)
    ax1.set_title('Response Time Over Time', fontsize=12)
    if any(success_rates):
        ax1.legend(loc='upper left')
    else:
        ax1.text(0.5, 0.5, 'No successful queries', transform=ax1.transAxes, ha='center')
        ax1.set_ylim(bottom=0)
    ax1.grid(True, alpha=0.3)
    
    # Plot 2: Success rate
    ax2.plot(timestamps, success_rates, marker='s', linewidth=2, color='#F18F01', label='Success Rate')
    ax2.set_ylabel('Success Rate (%)', fontsize=11)
    ax2.set_xlabel('Time', fontsize=11)
    ax2.set_title('Success Rate Over Time', fontsize=12)
    ax2.set_ylim([0, 105])
    ax2.set_yticks(range(0, 101, 25))
    ax2.yaxis.set_major_formatter(PercentFormatter(100, decimals=0))
    ax2.grid(True, alpha=0.3)
    if len(set(timestamps)) == 1:
        ax2.set_xticks(timestamps[:1], [timestamps[0].strftime('%Y-%m-%d %H:%M:%S')])
    else:
        locator = mdates.AutoDateLocator(minticks=3, maxticks=7)
        ax2.xaxis.set_major_locator(locator)
        ax2.xaxis.set_major_formatter(mdates.ConciseDateFormatter(locator))
    
    # Save chart
    if not output_path:
        Path(CHARTS_DIR).mkdir(exist_ok=True)
        safe_name = resolver_ip.replace('.', '_').replace(':', '_')
        output_path = os.path.join(CHARTS_DIR, f'dns_performance_{safe_name}.png')
    
    try:
        fig.savefig(output_path, dpi=150)
    finally:
        plt.close(fig)
    
    return output_path

def create_comparison_chart(output_path: Optional[str] = None) -> Optional[str]:
    """Create a comparison chart for all resolvers from the latest test."""
    stats_history = load_stats_history()
    
    if not stats_history.get("test_runs"):
        logging.warning("No historical data available for comparison chart")
        return None
    
    latest_run = stats_history["test_runs"][-1]
    ranked = sorted(
        latest_run["resolvers"].items(),
        key=lambda item: item[1]["avg_time"] if item[1]["success_rate"] > 0 else float('inf'),
    )
    if not ranked:
        logging.warning("No resolver results available for comparison chart")
        return None

    resolver_labels = [
        f"{fill(data['description'], width=18)}\n{fill(ip, width=28)}"
        for ip, data in ranked
    ]
    rows = list(range(len(ranked)))
    response_times = [data['avg_time'] if data['success_rate'] > 0 else 0 for _, data in ranked]
    success_rates = [data['success_rate'] * 100 for _, data in ranked]
    lines_per_row = max(label.count('\n') + 1 for label in resolver_labels)
    height = max(3.3, 1.9 + len(rows) * (0.28 + 0.14 * lines_per_row))
    fig, (labels, latency, latency_values, success, success_values) = plt.subplots(
        1, 5, figsize=(12, height), sharey=True, layout='constrained',
        width_ratios=[3.2, 3, 1.25, 3, 0.85], facecolor='#F5F7FC',
    )
    fig.get_layout_engine().set(w_pad=0.16, h_pad=0.15, wspace=0.02)
    timestamp = datetime.fromisoformat(latest_run["timestamp"]).strftime('%Y-%m-%d %H:%M:%S')
    ink, muted = '#182641', '#4F6078'
    fig.suptitle('DNS resolver comparison', x=0.02, ha='left',
                 fontsize=15, fontweight='semibold', color=ink)
    fig.text(0.98, 1 - 0.15 / height, f'Test run: {timestamp}',
             ha='right', va='top', fontsize=10, color=muted)

    labels.set_ylim(len(rows) - 0.5, -0.5)
    for ax in fig.axes:
        ax.set_facecolor('none')
        ax.set_yticks([])
        for spine in ax.spines.values():
            spine.set_visible(False)
    for ax in (labels, latency_values, success_values):
        ax.set_xticks([])
    for ax in (latency, success):
        ax.set_axisbelow(True)
        ax.grid(axis='x', color='#D8E0EC', linewidth=0.75)
        ax.tick_params(axis='x', length=0, labelsize=9, colors=muted, pad=6)

    labels.set_title('Resolver', loc='left', color=ink, fontsize=11, fontweight='bold', pad=12)
    latency.set_title('Average response time', loc='left', color=ink, fontsize=11, fontweight='bold', pad=12)
    success.set_title('Successful queries', loc='left', color=ink, fontsize=11, fontweight='bold', pad=12)
    latency.set_xlabel('Milliseconds · lower is faster', color=muted, fontsize=9)
    latency.set_xlim(0, max(response_times) * 1.05 or 1)
    latency.xaxis.set_major_locator(MaxNLocator(nbins=5, steps=[1, 2, 2.5, 5, 10]))
    latency.barh(rows, response_times, height=0.48, color='#305DB5')
    if not any(success_rates):
        latency.xaxis.set_visible(False)

    success.set_xlim(0, 100)
    success.set_xticks(range(0, 101, 25))
    success.xaxis.set_major_formatter(PercentFormatter(100, decimals=0))
    success.barh(rows, [100] * len(rows), height=0.48, color='#E1E8F2')
    success.barh(rows, success_rates, height=0.48, color='#14776D')

    # Dedicated value columns keep even the widest labels clear of the bars and axes.
    for row, label in enumerate(resolver_labels):
        labels.text(0, row, label, va='center', color=ink, fontsize=10, parse_math=False)
        response = f'{response_times[row]:,.2f} ms' if success_rates[row] else 'No response'
        latency_values.text(0.98, row, response, ha='right', va='center', fontsize=9, color=ink)
        success_values.text(0.98, row, f'{success_rates[row]:.1f}%',
                            ha='right', va='center', fontsize=9, color=ink)
    
    # Save chart
    if not output_path:
        Path(CHARTS_DIR).mkdir(exist_ok=True)
        output_path = os.path.join(CHARTS_DIR, 'dns_comparison_latest.png')
    
    try:
        fig.savefig(output_path, dpi=150)
    finally:
        plt.close(fig)
    
    return output_path

def create_all_charts(resolver_stats: Dict[str, Statistics], console: Console) -> List[str]:
    """Create visualization chart."""
    created_charts = []
    
    try:
        # Create comparison chart
        console.print("\n[cyan]📊 Creating comparison chart...[/]")
        comparison_chart = create_comparison_chart()
        if comparison_chart:
            created_charts.append(comparison_chart)
            console.print(f"[green]✅ Comparison chart saved: {comparison_chart}[/]")
        
    except Exception as e:
        console.print(f"[yellow]⚠️  Error creating chart: {str(e)}[/]")
        logging.error(f"Error creating chart: {str(e)}", exc_info=True)
    
    return created_charts

def get_config_path() -> str:
    """Read only --config from the command line, before the config file is loaded."""
    pre_parser = argparse.ArgumentParser(add_help=False)
    pre_parser.add_argument("--config", type=str, default=CONFIG_FILE)
    args, _ = pre_parser.parse_known_args()
    return args.config

def parse_arguments(config: Config, config_path: str = CONFIG_FILE) -> Config:
    """Parse command-line arguments and return configuration (overrides config file)."""
    parser = argparse.ArgumentParser(
        description="DNS Resolver Speed Test Tool",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter
    )
    parser.add_argument("--timeout", type=float, default=config.timeout,
                      help="Timeout for DNS queries in seconds")
    parser.add_argument("--retries", type=int, default=config.max_retries,
                      help="Maximum number of retries for failed queries")
    parser.add_argument("--workers", type=int, default=config.max_workers,
                      help="Number of parallel workers")
    parser.add_argument("--max-failures", type=int, default=config.max_consecutive_failures,
                      help="Maximum consecutive failures before dropping resolver")
    parser.add_argument("--min-success-rate", type=float, default=config.min_success_rate,
                      help="Minimum success rate to consider resolver healthy")
    parser.add_argument("--quick-fail", type=int, default=config.quick_fail_threshold,
                      help="Number of quick timeouts before skipping remaining domains")
    parser.add_argument("--config", type=str, default=config_path,
                      help="Path to configuration file")
    parser.add_argument("--no-chart", action="store_true",
                      help="Skip chart generation after testing")
    parser.add_argument("--no-history", action="store_true",
                      help="Don't save results to history (charts won't be updated)")
    args = parser.parse_args()
    
    config_obj = Config(
        timeout=args.timeout,
        max_retries=args.retries,
        max_workers=args.workers,
        max_consecutive_failures=args.max_failures,
        min_success_rate=args.min_success_rate,
        quick_fail_threshold=args.quick_fail
    )
    
    return config_obj, not args.no_chart, args.no_history

def should_drop_resolver(ip: str, failure_history: Dict[str, int],
                         max_failures: int = DEFAULT_MAX_CONSECUTIVE_FAILURES) -> bool:
    """Check if a resolver should be dropped based on failure history."""
    return failure_history.get(ip, 0) >= max_failures

def update_failure_history(ip: str, success: bool, history: Dict[str, int]) -> None:
    """Update the failure history for a resolver."""
    if success:
        history[ip] = 0
    else:
        history[ip] = history.get(ip, 0) + 1

def test_resolver(resolver: DNSResolver, config: Config) -> Tuple[DNSResolver, List[DNSResult]]:
    """
    Test a resolver against all domains and gather results.
    
    Args:
        resolver: DNSResolver object to test
        config: Configuration settings
        
    Returns:
        Tuple of (resolver, list of results)
    """
    results = []
    quick_fail_count = 0
    
    for domain in TEST_DOMAINS:
        # If we've had too many quick failures, skip remaining domains
        if quick_fail_count >= config.quick_fail_threshold:
            logging.warning(f"Skipping remaining domains for {resolver.ip} due to multiple quick failures")
            # Add empty results for remaining domains
            remaining_domains = len(TEST_DOMAINS) - len(results)
            results.extend([DNSResult(None, "Skipped after multiple failures", datetime.now()) 
                          for _ in range(remaining_domains)])
            break
            
        result = test_resolver_speed(resolver, domain, config)
        results.append(result)
        
        # Check if this was a timeout failure
        if result.error and "timeout" in result.error.lower():
            quick_fail_count += 1
        else:
            quick_fail_count = 0  # Reset counter if we get any non-timeout response
            
    return resolver, results

def calculate_statistics(results: List[DNSResult]) -> Tuple[Optional[float], int]:
    """Calculate average response time and success count from results."""
    valid_times = [r.response_time for r in results if r.response_time is not None]
    success_count = len(valid_times)
    avg_time = mean(valid_times) if valid_times else None
    return avg_time, success_count

def main():
    """Main function to run DNS resolver speed tests."""
    global DNS_RESOLVERS, TEST_DOMAINS
    
    try:
        # Load configuration from file
        config_path = get_config_path()
        dns_resolvers, test_domains, file_config = load_config(config_path)
        
        # Parse command line arguments (can override file config)
        config, create_charts, no_history = parse_arguments(file_config, config_path)
        
        # Update global variables
        DNS_RESOLVERS = dns_resolvers
        TEST_DOMAINS = test_domains
        
        # Set up rich console for main output
        console = Console()
        progress_console = Console(stderr=True)  # Separate console for progress
        
        # Display configuration info
        console.print(f"[cyan]Using {len(DNS_RESOLVERS)} DNS resolvers and {len(TEST_DOMAINS)} test domains[/]")
        console.print(f"[dim]Configuration loaded from: {config_path}[/]\n")
        
        # Load test history
        failure_history = load_test_history()
        max_failures = config.max_consecutive_failures
        active_resolvers = [r for r in DNS_RESOLVERS if not should_drop_resolver(r.ip, failure_history, max_failures)]
        dropped_resolvers = [r for r in DNS_RESOLVERS if should_drop_resolver(r.ip, failure_history, max_failures)]
        
        if dropped_resolvers:
            console.print("[yellow]⚠️  The following DNS resolvers have been dropped due to consistent failures:[/]")
            for resolver in dropped_resolvers:
                console.print(f"   - {resolver.ip} ({resolver.description}): {failure_history[resolver.ip]} consecutive failures")
            console.print()
        
        all_results: Dict[str, List[DNSResult]] = {}
        resolver_stats: Dict[str, Statistics] = {}
        console_output = []  # Store results for later display
        
        # Test resolvers in parallel with progress bar
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
            TextColumn("[cyan]{task.fields[current_resolver]}"),
            TimeElapsedColumn(),
            console=progress_console,
            expand=True,
            refresh_per_second=4  # Slower refresh rate for more stable display
        ) as progress:
            task = progress.add_task(
                "[cyan]Testing DNS resolvers...", 
                total=len(active_resolvers),
                current_resolver="Starting..."
            )
            
            with concurrent.futures.ThreadPoolExecutor(max_workers=config.max_workers) as executor:
                # Submit all tasks first
                futures = {
                    executor.submit(test_resolver, resolver, config): resolver 
                    for resolver in active_resolvers
                }
                
                completed = 0
                for future in concurrent.futures.as_completed(futures):
                    resolver = futures[future]
                    # Update progress before starting to process results
                    progress.update(
                        task,
                        completed=completed,
                        current_resolver=f"Testing {resolver.ip} ({resolver.description})"
                    )
                    progress.refresh()
                    
                    # Now process the results
                    resolver, results = future.result()
                    all_results[resolver.ip] = results
                    completed += 1
                    
                    # Calculate statistics
                    avg_time, success_count = calculate_statistics(results)
                    stats = Statistics.from_results(results)
                    resolver_stats[resolver.ip] = stats
                    
                    # Update failure history
                    success = avg_time is not None and success_count > 0
                    update_failure_history(resolver.ip, success, failure_history)
                    
                    # Store formatted output
                    if success:
                        console_output.append(
                            f"[green]✅ {resolver.ip} ({resolver.description}): "
                            f"Average response time: {avg_time:.2f} ms "
                            f"({success_count}/{len(TEST_DOMAINS)} successful queries)[/]"
                        )
                    else:
                        failure_count = failure_history.get(resolver.ip, 0)
                        remaining_attempts = config.max_consecutive_failures - failure_count
                        console_output.append(
                            f"[red]❌ {resolver.ip} ({resolver.description}): No successful queries "
                            f"(Failed {failure_count} times, {remaining_attempts} attempts remaining)[/]"
                        )
                    
                    progress.advance(task)
        
        # Display results
        console.print("\n")  # Add space after progress bar
        for output in console_output:
            console.print(output)
            console.print()  # Add blank line between results
        
        # Create and display results table
        table = Table(title="DNS Resolver Performance")
        table.add_column("Resolver", style="cyan")
        table.add_column("Min (ms)", justify="right", style="green")
        table.add_column("Max (ms)", justify="right", style="red")
        table.add_column("Avg (ms)", justify="right", style="yellow")
        table.add_column("Success Rate", justify="right", style="blue")
        
        # Sort resolvers by average response time
        sorted_resolvers = sorted(
            resolver_stats.items(),
            key=lambda x: x[1].avg_time if x[1].avg_time > 0 else float('inf')
        )
        
        for ip, stats in sorted_resolvers:
            if stats.avg_time > 0:
                resolver = next(r for r in DNS_RESOLVERS if r.ip == ip)
                table.add_row(
                    f"{ip} ({resolver.description})",
                    f"{stats.min_time:.2f}",
                    f"{stats.max_time:.2f}",
                    f"{stats.avg_time:.2f}",
                    f"{stats.success_rate:.1%}"
                )
        
        console.print("\n")
        console.print(Panel.fit(table, title="DNS Resolver Performance Summary", padding=(1, 2)))
        
        # Save test history
        save_test_history(failure_history)
        
        # Save statistics to history for charts
        if not no_history:
            add_test_run_to_history(resolver_stats)
        
        # Create charts if requested
        if create_charts and not no_history:
            create_all_charts(resolver_stats, console)
        
    except KeyboardInterrupt:
        Console().print("\n[yellow]Test interrupted by user[/]")
        sys.exit(1)
    except Exception as e:
        Console().print(f"\n[red]Error: {str(e)}[/]")
        logging.error(f"Unexpected error: {str(e)}", exc_info=True)
        sys.exit(1)

    # No duplicate progress bar implementations needed - they are already handled in the previous section

if __name__ == '__main__':
    main()
