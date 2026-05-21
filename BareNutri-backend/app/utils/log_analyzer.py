"""
Log monitoring and analysis utilities
Provides tools to analyze and monitor application logs
"""
import json
from pathlib import Path
from datetime import datetime, timedelta
from typing import List, Dict, Optional
from collections import defaultdict, Counter


class LogAnalyzer:
    """Analyze and provide insights from log files"""
    
    def __init__(self, log_dir: Path = Path("logs")):
        self.log_dir = log_dir
    
    def read_json_logs(self, log_file: str, lines: int = None) -> List[Dict]:
        """Read JSON logs from file"""
        log_path = self.log_dir / log_file
        
        if not log_path.exists():
            return []
        
        logs = []
        with open(log_path, 'r') as f:
            for i, line in enumerate(f):
                if lines and i >= lines:
                    break
                try:
                    logs.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
        
        return logs
    
    def get_rate_limit_stats(self) -> Dict:
        """Get rate limiting statistics"""
        logs = self.read_json_logs("rate_limit_violations.log")
        
        if not logs:
            return {"total": 0, "by_ip": {}, "by_endpoint": {}}
        
        stats = {
            "total": len(logs),
            "by_ip": Counter(),
            "by_endpoint": Counter(),
            "last_violation": None,
            "violations_by_hour": defaultdict(int),
        }
        
        for log in logs:
            message = log.get("message", "")
            
            # Extract IP if available
            if "IP:" in message:
                ip = message.split("IP:")[1].split("|")[0].strip()
                stats["by_ip"][ip] += 1
            
            # Extract endpoint if available
            if "Endpoint:" in message:
                endpoint = message.split("Endpoint:")[1].split("|")[0].strip()
                stats["by_endpoint"][endpoint] += 1
            
            # Track hourly violations
            timestamp = log.get("timestamp", "")
            if timestamp:
                hour = timestamp.split("T")[0] + "T" + timestamp.split("T")[1][:2]
                stats["violations_by_hour"][hour] += 1
            
            stats["last_violation"] = log.get("timestamp")
        
        return stats
    
    def get_retry_stats(self) -> Dict:
        """Get retry operation statistics"""
        logs = self.read_json_logs("retry_errors.log")
        
        if not logs:
            return {"total_exhausted": 0, "by_function": {}, "common_exceptions": Counter()}
        
        stats = {
            "total_exhausted": len(logs),
            "by_function": Counter(),
            "common_exceptions": Counter(),
            "avg_attempts": 0,
            "total_attempts": 0,
        }
        
        attempt_counts = []
        
        for log in logs:
            message = log.get("message", "")
            
            # Extract function name
            if "Function:" in message:
                func = message.split("Function:")[1].split("|")[0].strip()
                stats["by_function"][func] += 1
            
            # Extract exception type
            if "Exception:" in message:
                exc = message.split("Exception:")[1].split(":")[0].strip()
                stats["common_exceptions"][exc] += 1
            
            # Extract attempts
            if "Attempts:" in message:
                try:
                    attempts = int(message.split("Attempts:")[1].split("|")[0].strip())
                    attempt_counts.append(attempts)
                    stats["total_attempts"] += attempts
                except (ValueError, IndexError):
                    pass
        
        if attempt_counts:
            stats["avg_attempts"] = stats["total_attempts"] / len(attempt_counts)
        
        return stats
    
    def get_error_stats(self) -> Dict:
        """Get error statistics"""
        logs = self.read_json_logs("errors.log")
        
        if not logs:
            return {"total": 0, "by_type": {}, "by_level": {}}
        
        stats = {
            "total": len(logs),
            "by_type": Counter(),
            "by_level": Counter(),
            "by_service": Counter(),
        }
        
        for log in logs:
            level = log.get("level", "UNKNOWN")
            stats["by_level"][level] += 1
            
            message = log.get("message", "")
            
            # Extract error type
            if "|" in message:
                error_type = message.split("|")[0].strip()
                stats["by_type"][error_type] += 1
            
            # Extract service if available
            if "Service:" in message:
                service = message.split("Service:")[1].split("|")[0].strip()
                stats["by_service"][service] += 1
        
        return stats
    
    def get_health_report(self) -> Dict:
        """Generate a health report combining all metrics"""
        rate_limit_stats = self.get_rate_limit_stats()
        retry_stats = self.get_retry_stats()
        error_stats = self.get_error_stats()
        
        report = {
            "timestamp": datetime.utcnow().isoformat(),
            "summary": {
                "total_rate_limit_violations": rate_limit_stats["total"],
                "total_retry_exhausted": retry_stats["total_exhausted"],
                "total_errors": error_stats["total"],
            },
            "rate_limiting": rate_limit_stats,
            "retry_operations": retry_stats,
            "errors": error_stats,
            "alerts": [],
        }
        
        # Generate alerts
        if rate_limit_stats["total"] > 10:
            report["alerts"].append({
                "level": "warning",
                "message": f"High rate limit violations: {rate_limit_stats['total']} in monitoring period"
            })
        
        if retry_stats["total_exhausted"] > 5:
            report["alerts"].append({
                "level": "warning",
                "message": f"High retry failures: {retry_stats['total_exhausted']} exhausted retries"
            })
        
        if error_stats["total"] > 20:
            report["alerts"].append({
                "level": "critical",
                "message": f"High error rate: {error_stats['total']} errors recorded"
            })
        
        return report


# Convenience functions
def print_rate_limit_report():
    """Print rate limiting report to console"""
    analyzer = LogAnalyzer()
    stats = analyzer.get_rate_limit_stats()
    
    print("\n" + "="*60)
    print("RATE LIMITING REPORT")
    print("="*60)
    print(f"Total Violations: {stats['total']}")
    print(f"\nTop IPs:")
    for ip, count in stats['by_ip'].most_common(5):
        print(f"  {ip}: {count} violations")
    print(f"\nTop Endpoints:")
    for endpoint, count in stats['by_endpoint'].most_common(5):
        print(f"  {endpoint}: {count} violations")
    print(f"\nLast Violation: {stats['last_violation']}")
    print("="*60 + "\n")


def print_retry_report():
    """Print retry operations report to console"""
    analyzer = LogAnalyzer()
    stats = analyzer.get_retry_stats()
    
    print("\n" + "="*60)
    print("RETRY OPERATIONS REPORT")
    print("="*60)
    print(f"Total Exhausted: {stats['total_exhausted']}")
    print(f"Average Attempts: {stats['avg_attempts']:.2f}")
    print(f"\nTop Functions:")
    for func, count in stats['by_function'].most_common(5):
        print(f"  {func}: {count} failures")
    print(f"\nTop Exceptions:")
    for exc, count in stats['common_exceptions'].most_common(5):
        print(f"  {exc}: {count} occurrences")
    print("="*60 + "\n")


def print_error_report():
    """Print error report to console"""
    analyzer = LogAnalyzer()
    stats = analyzer.get_error_stats()
    
    print("\n" + "="*60)
    print("ERROR REPORT")
    print("="*60)
    print(f"Total Errors: {stats['total']}")
    print(f"\nBy Level:")
    for level, count in stats['by_level'].items():
        print(f"  {level}: {count}")
    print(f"\nTop Error Types:")
    for error_type, count in stats['by_type'].most_common(5):
        print(f"  {error_type}: {count}")
    print(f"\nBy Service:")
    for service, count in stats['by_service'].most_common(5):
        print(f"  {service}: {count}")
    print("="*60 + "\n")


def print_health_report():
    """Print complete health report to console"""
    analyzer = LogAnalyzer()
    report = analyzer.get_health_report()
    
    print("\n" + "="*60)
    print("SYSTEM HEALTH REPORT")
    print("="*60)
    print(f"Timestamp: {report['timestamp']}")
    print(f"\nSummary:")
    for key, value in report['summary'].items():
        print(f"  {key}: {value}")
    
    if report['alerts']:
        print(f"\nAlerts:")
        for alert in report['alerts']:
            print(f"  [{alert['level'].upper()}] {alert['message']}")
    else:
        print(f"\n✓ No critical alerts")
    
    print("="*60 + "\n")
