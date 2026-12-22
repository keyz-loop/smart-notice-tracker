import 'dart:convert';

import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:http/http.dart' as http;

import '../core/config/app_config.dart';

class ApiException implements Exception {
  ApiException(this.message, {this.statusCode});
  final String message;
  final int? statusCode;

  @override
  String toString() => message;
}

/// Centralized REST API repository wrapping anonymous install token management.
class ApiClient {
  ApiClient({String? baseUrl})
      : baseUrl = baseUrl ?? AppConfig.apiBaseUrl,
        _storage = const FlutterSecureStorage();

  final String baseUrl;
  final FlutterSecureStorage _storage;
  static const _tokenKey = 'snt_install_token';
  static const _installIdKey = 'snt_install_id';
  String? _cachedToken;

  Future<String?> getToken() async {
    _cachedToken ??= await _storage.read(key: _tokenKey);
    return _cachedToken;
  }

  Future<void> saveSession(String installId, String token) async {
    _cachedToken = token;
    await _storage.write(key: _tokenKey, value: token);
    await _storage.write(key: _installIdKey, value: installId);
  }

  Future<void> clearSession() async {
    _cachedToken = null;
    await _storage.delete(key: _tokenKey);
    await _storage.delete(key: _installIdKey);
  }

  Future<Map<String, String>> _headers({bool includeAuth = true}) async {
    final headers = <String, String>{'Content-Type': 'application/json'};
    if (includeAuth) {
      final token = await getToken();
      if (token != null && token.isNotEmpty) {
        headers['X-Install-Token'] = token;
      }
    }
    return headers;
  }

  Future<Map<String, dynamic>> getJson(String path, {Map<String, String>? query}) async {
    final uri = Uri.parse('$baseUrl$path').replace(queryParameters: query);
    final resp = await http.get(uri, headers: await _headers()).timeout(const Duration(seconds: 20));
    return _parse(resp);
  }

  Future<Map<String, dynamic>> postJson(
    String path, {
    Map<String, dynamic>? body,
    bool includeAuth = true,
  }) async {
    final uri = Uri.parse('$baseUrl$path');
    final resp = await http
        .post(
          uri,
          headers: await _headers(includeAuth: includeAuth),
          body: body == null ? null : jsonEncode(body),
        )
        .timeout(const Duration(seconds: 25));
    return _parse(resp);
  }

  Future<Map<String, dynamic>> patchJson(String path, Map<String, dynamic> body) async {
    final uri = Uri.parse('$baseUrl$path');
    final resp = await http
        .patch(uri, headers: await _headers(), body: jsonEncode(body))
        .timeout(const Duration(seconds: 20));
    return _parse(resp);
  }

  Future<Map<String, dynamic>> deleteJson(String path) async {
    final uri = Uri.parse('$baseUrl$path');
    final resp =
        await http.delete(uri, headers: await _headers()).timeout(const Duration(seconds: 20));
    return _parse(resp);
  }

  Map<String, dynamic> _parse(http.Response resp) {
    final decoded = jsonDecode(resp.body) as Map<String, dynamic>;
    if (resp.statusCode >= 200 && resp.statusCode < 300) {
      return decoded;
    }
    final detail = (decoded['detail'] ?? decoded['message'] ?? 'Request failed').toString();
    throw ApiException(detail, statusCode: resp.statusCode);
  }
}
