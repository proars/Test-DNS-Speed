# DNS Speed Test Tool 🚀

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.x](https://img.shields.io/badge/python-3.x-blue.svg)](https://www.python.org/downloads/)
[![GitHub stars](https://img.shields.io/github/stars/proars/Test-DNS-Speed.svg)](https://github.com/proars/Test-DNS-Speed/stargazers)

![CLI summary](docs/images/cli-summary.png)

A high-performance DNS resolver benchmarking tool that helps you identify the fastest DNS servers for your infrastructure. Built with Python, this tool performs concurrent testing of multiple DNS resolvers against popular domains, providing detailed performance metrics and intelligent failure handling.

## 🎯 Key Features

- **Real-time Performance Testing**: Measures DNS response times in milliseconds
- **Parallel Processing**: Tests multiple DNS resolvers simultaneously
- **Smart Failure Detection**: Automatically identifies and drops unreliable DNS servers
- **Rich Visualization**: Beautiful progress bars, color-coded results, and a comparison chart of the latest run
- **Historical Analysis**: Automatically saves per-run statistics to `dns_stats.json` (last 100 runs)
- **Comprehensive Analytics**: Statistical analysis including min/max/avg response times
- **Production-Ready**: Built-in error handling and retry mechanisms
- **Configurable**: Easy JSON-based configuration for DNS servers and test domains

## 🌟 Why Choose DNS Speed Test?

- **Infrastructure Optimization**: Perfect for DevOps engineers and system administrators
- **Network Troubleshooting**: Quickly identify DNS-related performance issues
- **Performance Monitoring**: Track DNS performance across runs with saved per-run statistics
- **Cloud Performance**: Optimize DNS settings for cloud-based applications
- **ISP Comparison**: Compare DNS performance across different service providers
- **Latency Monitoring**: Detailed min/max/avg response time metrics for every resolver

## 📊 Technical Details

### Performance Features

- **Parallel Execution**: Uses Python's `concurrent.futures` for optimal performance
- **Smart Caching**: Maintains resolver history across runs
- **Adaptive Testing**: Drops unreliable resolvers to optimize testing time
- **Configurable Timeouts**: Customize query timeouts and retry attempts
- **Rich Statistics**: Comprehensive performance metrics and error tracking

### Reliability Features

- **Error Recovery**: Automatic retry for timeouts and other transient failures
- **Failure Tracking**: Persistent tracking of resolver reliability
- **Quick Fail**: Skips remaining domains for a resolver after consecutive query timeouts
- **Success Rate Analysis**: Calculates resolver health metrics
- **Detailed Logging**: Comprehensive error and performance logging
- **Graceful Interruption**: Ctrl+C saves partial results (failure history and statistics for resolvers that finished) unless `--no-history` is set

## 🚀 Quick Start

### Prerequisites

- Python 3 with `venv` and `pip` support

### Getting Started

First, set up the project:

1. Clone the repository:

   ```bash
   git clone https://github.com/proars/Test-DNS-Speed.git
   cd Test-DNS-Speed
   ```

2. On macOS or Linux, create and activate a virtual environment, then install the dependencies:

   ```bash
   python3 -m venv venv
   source venv/bin/activate
   python -m pip install -r requirements.txt
   ```

   `python -m pip` runs the active environment’s package installer without requiring a standalone `pip` command. Enter each command without a trailing backslash.

### Basic Usage

Run with default settings:

```bash
python main.py
```

### Run DNS Speed Test

Run tests with automatic chart generation:

```bash
python main.py
```

This will:
1. Test all DNS resolvers
2. Save results to history
3. Generate a comparison chart showing all DNS servers side-by-side

The chart is saved in the `charts/` directory as `dns_comparison_latest.png`.

Resolvers with zero successful queries are not hidden: they appear in the summary table with "No response".

### Quick Testing (Skip Charts)

If you want to skip chart generation for faster testing:

```bash
python main.py --no-chart
```

### Advanced Configuration

You can customize DNS resolvers and test domains using a `config.json` file:

```json
{
  "dns_resolvers": [
    {
      "ip": "8.8.8.8",
      "description": "Google Public DNS",
      "enabled": true
    },
    {
      "ip": "1.1.1.1",
      "description": "Cloudflare DNS",
      "enabled": true
    }
  ],
  "test_domains": [
    "google.com",
    "amazon.com",
    "github.com"
  ],
  "settings": {
    "timeout": 1.0,
    "max_retries": 1,
    "max_workers": 10,
    "max_consecutive_failures": 3,
    "min_success_rate": 0.5,
    "quick_fail_threshold": 3
  }
}
```

The tool will automatically load `config.json` if present, otherwise it uses default values.

#### Customizing via Command Line

Command-line arguments override config file settings:

```bash
python main.py --timeout 3.0 --retries 3 --workers 15 --max-failures 5
```

Available options:

| Option | Description | Default |
|--------|-------------|---------|
| `--timeout` | DNS query timeout (seconds) | 1.0 |
| `--retries` | Maximum query retries | 1 |
| `--workers` | Parallel worker count | 10 |
| `--max-failures` | Failures before dropping resolver | 3 |
| `--min-success-rate` | Resolvers below this success rate are flagged ⚠ in the output (display only, doesn't affect dropping) | 0.5 |
| `--quick-fail` | Consecutive timeouts before skipping remaining domains | 3 |
| `--config` | Path to config file | config.json |
| `--no-chart` | Skip chart generation | False |
| `--no-history` | Don't save results to history (`dns_test_history.json` and `dns_stats.json`) and skip chart generation | False |

Note: retries apply to timeouts and other errors (e.g. server refusal / SERVFAIL) but not to NXDOMAIN or NoAnswer, which fail immediately. Each query is therefore attempted at most `--retries` + 1 times.

## 📊 Visualization & Charts

The tool generates a comparison chart of the latest test run and saves per-run statistics to `dns_stats.json` (last 100 runs).

### Generating Charts

```bash
# Run a test (comparison chart generated automatically)
python main.py

# Run again - the chart is regenerated from the latest run only;
# per-run statistics accumulate in dns_stats.json (last 100 runs)
python main.py  # Run 1
python main.py  # Run 2
python main.py  # Run 3

# Skip chart generation for faster testing
python main.py --no-chart
```

### Comparison Chart

![Comparison chart](docs/images/dns_comparison.png)

**File:** `charts/dns_comparison_latest.png`

**Features:**
- Side-by-side comparison of all DNS resolvers from the latest run
- Blue bars for average response time and green bars for success rate (on a gray track)
- Sorted by average response time, slowest resolvers last
- Response time and success rate values shown in dedicated columns
- Resolvers with no successful queries appear with "No response"

### Chart Features

- 🎨 **Color Coding**: Blue bars show response time and green bars show success rate
- 📊 **Statistical Data**: Average response times and success rates
- 🕐 **Time-stamped**: Shows when the test was performed
- 💾 **Auto-saved**: Chart saved to `charts/` directory


## 🔧 Advanced Features

### Custom DNS Resolvers

Add your own DNS resolvers by modifying the `DNS_RESOLVERS` list in `main.py`:

```python
DNS_RESOLVERS = [
    DNSResolver('8.8.8.8', 'Google Public DNS'),
    DNSResolver('1.1.1.1', 'Cloudflare DNS'),
    # Add your custom resolvers here
]
```

### Test Domains

Customize the test domains in `main.py`:

```python
TEST_DOMAINS = [
    "example.com",
    "google.com",
    # Add your domains here
]
```

## 📝 Contributing

Contributions are welcome! Please feel free to submit a Pull Request. For major changes, please open an issue first to discuss what you would like to change.

1. Fork the repository
2. Create your feature branch (`git checkout -b feature/AmazingFeature`)
3. Commit your changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to the branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

Other ways to help: report bugs and suggest features, improve documentation, or share your experience.

## 🌟 Star the Project

If you find this tool useful, please consider giving it a star on GitHub! It helps others discover the project and motivates further development.



## 📋 Output Files and Configuration

### Generated Files

- `dns_test_history.json`: Consecutive failed runs per resolver, used to drop unreliable resolvers
- `dns_test.log`: Detailed error messages and events
- `dns_stats.json`: Per-run statistics, keeping the last 100 runs, each with:
  - Average/min/max response time per resolver
  - Success rates
  - Query counts
- `charts/`: Comparison chart image, `dns_comparison_latest.png` (overwritten on each run)

### Default Resolvers

The tool comes pre-configured with popular DNS resolvers:

- Google Public DNS (8.8.8.8)
- Cloudflare DNS (1.1.1.1)
- Quad9 DNS (9.9.9.9)
- OpenDNS (208.67.222.222)

## ❓ Learn More

For detailed information about DNS resolver speed testing, visit [How to Test DNS Resolver Speed](https://arstech.net/how-to-test-dns-resolver-speed/)

## ⚖️ License

This project is open source under the [MIT License](LICENSE).

### Permissions

- ✔️ Use commercially
- ✔️ Modify
- ✔️ Distribute
- ✔️ Use privately

### License Terms

- Include the original license and copyright notice

---

Made with ❤️ by [proars](https://github.com/proars)

## 🔍 Keywords

DNS, Speed Test, Network Performance, DNS Resolver, Python, Network Tools, DNS Benchmark, DNS Performance, Network Monitoring, System Administration, DevOps, Network Optimization
