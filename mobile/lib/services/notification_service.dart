import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter_local_notifications/flutter_local_notifications.dart';

/// Push & local notification manager.
/// Initializes Firebase Messaging gracefully so the app keeps working with in-app inbox
/// when google-services.json has not yet been provided for a build environment.
class NotificationService {
  NotificationService();

  final FlutterLocalNotificationsPlugin _local = FlutterLocalNotificationsPlugin();
  bool fcmAvailable = false;

  Future<void> initLocal() async {
    const android = AndroidInitializationSettings('@mipmap/ic_launcher');
    const ios = DarwinInitializationSettings();
    await _local.initialize(const InitializationSettings(android: android, iOS: ios));
  }

  Future<String?> initFcmAndGetToken() async {
    try {
      await Firebase.initializeApp();
      final messaging = FirebaseMessaging.instance;
      fcmAvailable = true;
      await messaging.requestPermission(alert: true, badge: true, sound: true);
      final token = await messaging.getToken();
      FirebaseMessaging.onMessage.listen((msg) {
        final notif = msg.notification;
        if (notif != null) {
          showLocalAlert(
            id: DateTime.now().millisecondsSinceEpoch ~/ 1000,
            title: notif.title ?? 'Smart Notice Tracker',
            body: notif.body ?? '',
          );
        }
      });
      return token;
    } catch (_) {
      fcmAvailable = false;
      return null;
    }
  }

  Future<bool> requestPermissionOnly() async {
    try {
      final androidImpl =
          _local.resolvePlatformSpecificImplementation<AndroidFlutterLocalNotificationsPlugin>();
      final granted = await androidImpl?.requestNotificationsPermission();
      return granted ?? true;
    } catch (_) {
      return false;
    }
  }

  Future<void> showLocalAlert({
    required int id,
    required String title,
    required String body,
  }) async {
    const details = NotificationDetails(
      android: AndroidNotificationDetails(
        'snt_notices',
        'Notice Alerts',
        channelDescription: 'New public notices, updates, and deadline reminders.',
        importance: Importance.high,
        priority: Priority.high,
      ),
      iOS: DarwinNotificationDetails(),
    );
    await _local.show(id, title, body, details);
  }
}
