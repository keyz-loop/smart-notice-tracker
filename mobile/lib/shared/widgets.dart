import 'package:flutter/material.dart';

import '../core/theme/app_theme.dart';

/// Original vector logo combining a document card, notification bell, and tracking arc.
class SmartNoticeLogo extends StatelessWidget {
  const SmartNoticeLogo({super.key, this.size = 48});

  final double size;

  @override
  Widget build(BuildContext context) {
    return Semantics(
      label: 'Smart Notice Tracker logo',
      child: SizedBox(
        width: size,
        height: size,
        child: CustomPaint(painter: _LogoPainter()),
      ),
    );
  }
}

class _LogoPainter extends CustomPainter {
  @override
  void paint(Canvas canvas, Size size) {
    final w = size.width;
    final h = size.height;

    // Rounded deep blue shield container
    final bgPaint = Paint()..color = AppTheme.primaryBlue;
    canvas.drawRRect(
      RRect.fromRectAndRadius(Rect.fromLTWH(0, 0, w, h), Radius.circular(w * 0.24)),
      bgPaint,
    );

    // Teal tracking ring arc
    final ringPaint = Paint()
      ..color = AppTheme.secondaryTeal
      ..style = PaintingStyle.stroke
      ..strokeWidth = w * 0.075
      ..strokeCap = StrokeCap.round;
    canvas.drawArc(
      Rect.fromLTWH(w * 0.14, h * 0.14, w * 0.72, h * 0.72),
      -2.2,
      4.4,
      false,
      ringPaint,
    );

    // Document card inside
    final docRect = RRect.fromRectAndRadius(
      Rect.fromLTWH(w * 0.29, h * 0.26, w * 0.42, h * 0.50),
      Radius.circular(w * 0.07),
    );
    canvas.drawRRect(docRect, Paint()..color = Colors.white);

    // Lines on document
    final linePaint = Paint()
      ..color = AppTheme.primaryBlue.withValues(alpha: 0.7)
      ..strokeWidth = w * 0.045
      ..strokeCap = StrokeCap.round;
    canvas.drawLine(Offset(w * 0.37, h * 0.44), Offset(w * 0.63, h * 0.44), linePaint);
    canvas.drawLine(Offset(w * 0.37, h * 0.56), Offset(w * 0.58, h * 0.56), linePaint);

    // Notification bell dot at top right
    canvas.drawCircle(Offset(w * 0.68, h * 0.27), w * 0.12, Paint()..color = const Color(0xFFF59E0B));
    canvas.drawCircle(
      Offset(w * 0.68, h * 0.27),
      w * 0.12,
      Paint()
        ..color = Colors.white
        ..style = PaintingStyle.stroke
        ..strokeWidth = w * 0.03,
    );
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}

/// Accessible status badge pairing color, icon, and text label (never color alone).
class StatusBadge extends StatelessWidget {
  const StatusBadge({super.key, required this.statusCode, required this.label});

  final String statusCode;
  final String label;

  @override
  Widget build(BuildContext context) {
    final (Color bg, Color fg, IconData icon) = switch (statusCode) {
      'new_notice_found' => (
          const Color(0xFFE6F6EE),
          AppTheme.successGreen,
          Icons.notifications_active,
        ),
      'paused' => (
          const Color(0xFFECEFF3),
          const Color(0xFF475467),
          Icons.pause_circle_outline,
        ),
      'retrying' => (
          const Color(0xFFFEF3C7),
          AppTheme.warningAmber,
          Icons.sync_problem,
        ),
      'check_failed' => (
          const Color(0xFFFEE4E2),
          AppTheme.errorRed,
          Icons.error_outline,
        ),
      _ => (
          const Color(0xFFE0F2FE),
          AppTheme.primaryBlue,
          Icons.check_circle_outline,
        ),
    };

    return Semantics(
      label: 'Status: $label',
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
        decoration: BoxDecoration(
          color: bg,
          borderRadius: BorderRadius.circular(999),
          border: Border.all(color: fg.withValues(alpha: 0.35)),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(icon, size: 16, color: fg),
            const SizedBox(width: 6),
            Text(
              label,
              style: TextStyle(color: fg, fontSize: 12.5, fontWeight: FontWeight.w700),
            ),
          ],
        ),
      ),
    );
  }
}

/// Prominent "सुनकर समझें / Listen & Understand" TTS button required across key screens.
class SpeakerButton extends StatelessWidget {
  const SpeakerButton({
    super.key,
    required this.label,
    required this.onPressed,
    this.compact = false,
  });

  final String label;
  final VoidCallback onPressed;
  final bool compact;

  @override
  Widget build(BuildContext context) {
    if (compact) {
      return IconButton.tonal(
        tooltip: label,
        onPressed: onPressed,
        icon: const Icon(Icons.volume_up_rounded),
      );
    }
    return OutlinedButton.icon(
      onPressed: onPressed,
      icon: const Icon(Icons.volume_up_rounded),
      label: Text(label),
    );
  }
}

/// Explicit offline state banner (never pretends cached data is live).
class OfflineBanner extends StatelessWidget {
  const OfflineBanner({super.key, required this.message, this.onRetry});

  final String message;
  final VoidCallback? onRetry;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
      color: const Color(0xFFFEF3C7),
      child: Row(
        children: [
          const Icon(Icons.cloud_off_rounded, color: AppTheme.warningAmber, size: 20),
          const SizedBox(width: 10),
          Expanded(
            child: Text(
              message,
              style: const TextStyle(
                color: Color(0xFF78350F),
                fontSize: 13,
                fontWeight: FontWeight.w600,
              ),
            ),
          ),
          if (onRetry != null)
            TextButton(onPressed: onRetry, child: const Text('Retry')),
        ],
      ),
    );
  }
}

/// Reusable empty state widget.
class EmptyStateView extends StatelessWidget {
  const EmptyStateView({
    super.key,
    required this.icon,
    required this.title,
    required this.message,
    this.actionLabel,
    this.onAction,
  });

  final IconData icon;
  final String title;
  final String message;
  final String? actionLabel;
  final VoidCallback? onAction;

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(icon, size: 56, color: AppTheme.secondaryTeal),
            const SizedBox(height: 16),
            Text(title, textAlign: TextAlign.center, style: Theme.of(context).textTheme.titleLarge),
            const SizedBox(height: 8),
            Text(message, textAlign: TextAlign.center, style: Theme.of(context).textTheme.bodyMedium),
            if (actionLabel != null && onAction != null) ...[
              const SizedBox(height: 20),
              FilledButton(onPressed: onAction, child: Text(actionLabel!)),
            ],
          ],
        ),
      ),
    );
  }
}

/// Dedicated Error & Retry State (Screen 25).
class ErrorRetryView extends StatelessWidget {
  const ErrorRetryView({
    super.key,
    required this.title,
    required this.message,
    required this.retryLabel,
    required this.onRetry,
  });

  final String title;
  final String message;
  final String retryLabel;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            const Icon(Icons.error_outline_rounded, size: 56, color: AppTheme.errorRed),
            const SizedBox(height: 16),
            Text(title, textAlign: TextAlign.center, style: Theme.of(context).textTheme.titleLarge),
            const SizedBox(height: 8),
            Text(message, textAlign: TextAlign.center),
            const SizedBox(height: 20),
            FilledButton.icon(
              onPressed: onRetry,
              icon: const Icon(Icons.refresh_rounded),
              label: Text(retryLabel),
            ),
          ],
        ),
      ),
    );
  }
}

IconData categoryIcon(String iconName) => switch (iconName) {
      'work' => Icons.work_outline_rounded,
      'train' => Icons.train_rounded,
      'account_balance' => Icons.account_balance_rounded,
      'assignment' => Icons.assignment_outlined,
      'military_tech' => Icons.military_tech_outlined,
      'location_city' => Icons.location_city_rounded,
      'school' => Icons.school_outlined,
      'badge' => Icons.badge_outlined,
      'event' => Icons.event_outlined,
      'volunteer_activism' => Icons.volunteer_activism_outlined,
      'menu_book' => Icons.menu_book_outlined,
      'laptop_mac' => Icons.laptop_mac_rounded,
      'policy' => Icons.policy_outlined,
      'gavel' => Icons.gavel_rounded,
      _ => Icons.article_outlined,
    };
