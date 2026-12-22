import 'dart:convert';

import 'package:path/path.dart' as p;
import 'package:sqflite/sqflite.dart';

/// Local SQLite cache for offline reading of notices, summaries, trackers, and saved items.
class LocalCacheService {
  Database? _db;

  Future<Database> _database() async {
    if (_db != null) return _db!;
    final dbPath = await getDatabasesPath();
    _db = await openDatabase(
      p.join(dbPath, 'snt_offline_cache.db'),
      version: 1,
      onCreate: (db, version) async {
        await db.execute('''
          CREATE TABLE cached_notices (
            id TEXT PRIMARY KEY,
            payload TEXT NOT NULL,
            is_saved INTEGER NOT NULL DEFAULT 0,
            cached_at TEXT NOT NULL
          )
        ''');
        await db.execute('''
          CREATE TABLE cached_trackers (
            id TEXT PRIMARY KEY,
            payload TEXT NOT NULL,
            cached_at TEXT NOT NULL
          )
        ''');
        await db.execute('''
          CREATE TABLE cached_summaries (
            cache_key TEXT PRIMARY KEY,
            payload TEXT NOT NULL,
            cached_at TEXT NOT NULL
          )
        ''');
      },
    );
    return _db!;
  }

  Future<void> cacheNotices(List<Map<String, dynamic>> notices) async {
    final db = await _database();
    final batch = db.batch();
    final now = DateTime.now().toIso8601String();
    for (final n in notices) {
      batch.insert(
        'cached_notices',
        {
          'id': n['id'],
          'payload': jsonEncode(n),
          'is_saved': (n['is_saved'] == true) ? 1 : 0,
          'cached_at': now,
        },
        conflictAlgorithm: ConflictAlgorithm.replace,
      );
    }
    await batch.commit(noResult: true);
  }

  Future<List<Map<String, dynamic>>> getCachedNotices({bool onlySaved = false}) async {
    final db = await _database();
    final rows = await db.query(
      'cached_notices',
      where: onlySaved ? 'is_saved = 1' : null,
      orderBy: 'cached_at DESC',
      limit: 100,
    );
    return rows.map((r) => jsonDecode(r['payload'] as String) as Map<String, dynamic>).toList();
  }

  Future<void> cacheTrackers(List<Map<String, dynamic>> trackers) async {
    final db = await _database();
    final batch = db.batch();
    final now = DateTime.now().toIso8601String();
    await db.delete('cached_trackers');
    for (final t in trackers) {
      batch.insert('cached_trackers', {
        'id': t['id'],
        'payload': jsonEncode(t),
        'cached_at': now,
      });
    }
    await batch.commit(noResult: true);
  }

  Future<List<Map<String, dynamic>>> getCachedTrackers() async {
    final db = await _database();
    final rows = await db.query('cached_trackers', orderBy: 'cached_at DESC');
    return rows.map((r) => jsonDecode(r['payload'] as String) as Map<String, dynamic>).toList();
  }

  Future<void> cacheSummary(String noticeId, String lang, Map<String, dynamic> summary) async {
    final db = await _database();
    await db.insert(
      'cached_summaries',
      {
        'cache_key': '$noticeId:$lang',
        'payload': jsonEncode(summary),
        'cached_at': DateTime.now().toIso8601String(),
      },
      conflictAlgorithm: ConflictAlgorithm.replace,
    );
  }

  Future<Map<String, dynamic>?> getCachedSummary(String noticeId, String lang) async {
    final db = await _database();
    final rows = await db.query(
      'cached_summaries',
      where: 'cache_key = ?',
      whereArgs: ['$noticeId:$lang'],
      limit: 1,
    );
    if (rows.isEmpty) return null;
    return jsonDecode(rows.first['payload'] as String) as Map<String, dynamic>;
  }

  Future<int> estimateStorageBytes() async {
    final db = await _database();
    final tables = ['cached_notices', 'cached_trackers', 'cached_summaries'];
    var total = 0;
    for (final t in tables) {
      final r = await db.rawQuery('SELECT COALESCE(SUM(LENGTH(payload)), 0) AS sz FROM $t');
      total += (r.first['sz'] as int?) ?? 0;
    }
    return total;
  }

  Future<void> clearAll() async {
    final db = await _database();
    await db.delete('cached_notices');
    await db.delete('cached_trackers');
    await db.delete('cached_summaries');
  }
}
