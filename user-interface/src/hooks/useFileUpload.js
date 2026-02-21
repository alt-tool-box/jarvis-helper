import { useState, useCallback } from 'react';
import { API_URL } from '../utils/constants';

/**
 * Hook for uploading files to MinIO storage.
 * Returns file URL for use in chat messages.
 */
export function useFileUpload() {
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [error, setError] = useState(null);

  /**
   * Upload a file to MinIO storage.
   * @param {File} file - The file to upload
   * @param {string} token - JWT auth token
   * @returns {Promise<{success: boolean, url?: string, file?: object, error?: string}>}
   */
  const uploadFile = useCallback(async (file, token) => {
    if (!file || !token) {
      return { success: false, error: 'File and token are required' };
    }

    setUploading(true);
    setUploadProgress(0);
    setError(null);

    try {
      // Create FormData for multipart upload
      const formData = new FormData();
      formData.append('file', file);

      // Upload to MinIO via backend API
      const response = await fetch(`${API_URL}/files/upload`, {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${token}`,
        },
        body: formData,
      });

      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        throw new Error(errorData.detail || `Upload failed: ${response.status}`);
      }

      const result = await response.json();
      setUploadProgress(100);

      if (result.success) {
        // Return file metadata with URL
        return {
          success: true,
          url: result.url,
          file: {
            file_id: result.file_id,
            url: result.url,
            filename: result.filename,
            content_type: result.content_type,
            size: result.size,
            type: getSimpleType(result.content_type),
          },
        };
      } else {
        throw new Error(result.error || 'Upload failed');
      }

    } catch (err) {
      console.error('Upload error:', err);
      setError(err.message);
      return { success: false, error: err.message };
    } finally {
      setUploading(false);
    }
  }, []);

  /**
   * Upload a base64-encoded file.
   * @param {string} base64Data - Base64 file data
   * @param {string} filename - Original filename
   * @param {string} token - JWT auth token
   * @returns {Promise<{success: boolean, url?: string, file?: object, error?: string}>}
   */
  const uploadBase64 = useCallback(async (base64Data, filename, token) => {
    if (!base64Data || !token) {
      return { success: false, error: 'Data and token are required' };
    }

    setUploading(true);
    setUploadProgress(0);
    setError(null);

    try {
      const response = await fetch(`${API_URL}/files/upload-base64`, {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          file_data: base64Data,
          filename: filename,
        }),
      });

      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        throw new Error(errorData.detail || `Upload failed: ${response.status}`);
      }

      const result = await response.json();
      setUploadProgress(100);

      if (result.success) {
        return {
          success: true,
          url: result.url,
          file: {
            file_id: result.file_id,
            url: result.url,
            filename: result.filename,
            content_type: result.content_type,
            size: result.size,
            type: getSimpleType(result.content_type),
          },
        };
      } else {
        throw new Error(result.error || 'Upload failed');
      }

    } catch (err) {
      console.error('Upload error:', err);
      setError(err.message);
      return { success: false, error: err.message };
    } finally {
      setUploading(false);
    }
  }, []);

  return {
    uploadFile,
    uploadBase64,
    uploading,
    uploadProgress,
    error,
    clearError: () => setError(null),
  };
}

/**
 * Get simplified file type from MIME type.
 */
function getSimpleType(contentType) {
  if (!contentType) return 'unknown';
  
  if (contentType.startsWith('image/')) return 'image';
  if (contentType === 'application/pdf') return 'pdf';
  if (contentType.includes('presentation') || contentType.includes('powerpoint')) return 'pptx';
  if (contentType.includes('markdown') || contentType === 'text/markdown') return 'markdown';
  if (contentType.startsWith('audio/')) return 'audio';
  
  return 'unknown';
}

export default useFileUpload;
