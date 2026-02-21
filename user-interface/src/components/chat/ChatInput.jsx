import React, { useRef, useState, memo } from 'react';
import { Send, X, Paperclip, FileText, Presentation, FileCode, Music, Image, Wand2, Loader2 } from 'lucide-react';
import styles from './styles.module.css';

// File type configurations
const FILE_TYPES = {
  image: { icon: Image, label: 'Image', maxSize: 10 * 1024 * 1024 },
  pdf: { icon: FileText, label: 'PDF', maxSize: 20 * 1024 * 1024 },
  pptx: { icon: Presentation, label: 'PowerPoint', maxSize: 50 * 1024 * 1024 },
  markdown: { icon: FileCode, label: 'Markdown', maxSize: 5 * 1024 * 1024 },
  audio: { icon: Music, label: 'Audio', maxSize: 25 * 1024 * 1024 },
};

// Extension to type mapping
const EXT_MAP = {
  jpg: 'image', jpeg: 'image', png: 'image', gif: 'image', webp: 'image',
  pdf: 'pdf',
  pptx: 'pptx', ppt: 'pptx',
  md: 'markdown', markdown: 'markdown',
  mp3: 'audio', wav: 'audio', ogg: 'audio', m4a: 'audio', webm: 'audio',
};

// File type hints - static component
const FileTypeHints = memo(({ imageGenEnabled }) => (
  <div className={styles.fileTypeHints}>
    <span className={styles.hintLabel}>Supported:</span>
    <span className={styles.hintItem}><Image size={12} />Image</span>
    <span className={styles.hintItem}><FileText size={12} />PDF</span>
    <span className={styles.hintItem}><Presentation size={12} />PPT</span>
    <span className={styles.hintItem}><FileCode size={12} />MD</span>
    <span className={styles.hintItem}><Music size={12} />Audio</span>
    {imageGenEnabled && (
      <span className={`${styles.hintItem} ${styles.hintItemImageGen}`}><Wand2 size={12} />/imagine</span>
    )}
  </div>
));

export function ChatInput({ 
  value, 
  onChange, 
  onSend, 
  disabled, 
  isProcessing,
  selectedFile,
  onFileSelect,
  onFileClear,
  onFileUpload,  // New: function to upload file to MinIO
  imageGenEnabled
}) {
  const fileInputRef = useRef(null);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadError, setUploadError] = useState(null);

  // File handler - uploads to MinIO immediately
  const handleFileChange = async (e) => {
    const file = e.target.files?.[0];
    e.target.value = ''; // Reset input
    
    if (!file) return;
    
    // Get extension and type
    const ext = file.name.split('.').pop()?.toLowerCase() || '';
    const fileType = EXT_MAP[ext];
    
    if (!fileType) {
      alert('Unsupported file type.');
      return;
    }
    
    // Check size
    const maxSize = FILE_TYPES[fileType]?.maxSize || 10 * 1024 * 1024;
    if (file.size > maxSize) {
      alert(`File too large. Max: ${Math.round(maxSize / (1024 * 1024))}MB`);
      return;
    }
    
    // Upload to MinIO immediately
    setIsUploading(true);
    setUploadError(null);
    
    try {
      const uploadResult = await onFileUpload(file);
      
      if (!uploadResult || !uploadResult.success) {
        throw new Error(uploadResult?.error || 'Upload failed');
      }
      
      // Update state with MinIO URL for preview
      onFileSelect({
        file,
        type: uploadResult.file.type || fileType,
        name: uploadResult.file.filename || file.name,
        size: uploadResult.file.size || file.size,
        previewUrl: uploadResult.file.url, // MinIO URL for preview
        // MinIO metadata for sending with message
        file_id: uploadResult.file.file_id,
        url: uploadResult.file.url,
        content_type: uploadResult.file.content_type,
        uploaded: true, // Flag to indicate already uploaded
      });
    } catch (err) {
      console.error('File upload error:', err);
      setUploadError(err.message);
      alert(`Failed to upload file: ${err.message}`);
    } finally {
      setIsUploading(false);
    }
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      onSend();
    }
  };

  const handlePaste = async (e) => {
    const items = e.clipboardData?.items;
    if (!items || isUploading) return;

    for (const item of items) {
      if (item.type.startsWith('image/')) {
        e.preventDefault();
        const file = item.getAsFile();
        if (file) {
          // Upload pasted image to MinIO
          setIsUploading(true);
          setUploadError(null);
          
          try {
            const uploadResult = await onFileUpload(file);
            
            if (!uploadResult || !uploadResult.success) {
              throw new Error(uploadResult?.error || 'Upload failed');
            }
            
            onFileSelect({
              file,
              type: 'image',
              name: uploadResult.file.filename || 'pasted-image.png',
              size: uploadResult.file.size || file.size,
              previewUrl: uploadResult.file.url,
              file_id: uploadResult.file.file_id,
              url: uploadResult.file.url,
              content_type: uploadResult.file.content_type,
              uploaded: true,
            });
          } catch (err) {
            console.error('Paste upload error:', err);
            setUploadError(err.message);
            alert(`Failed to upload pasted image: ${err.message}`);
          } finally {
            setIsUploading(false);
          }
        }
        return;
      }
    }
  };

  const canSend = (value.trim() || selectedFile) && !disabled && !isProcessing && !isUploading;
  const FileIcon = selectedFile ? (FILE_TYPES[selectedFile.type]?.icon || Paperclip) : Paperclip;

  const getPreviewClass = () => {
    const classes = [styles.inputFilePreview];
    if (selectedFile?.type === 'image') classes.push(styles.inputFilePreviewImage);
    if (selectedFile?.type === 'pdf') classes.push(styles.inputFilePreviewPdf);
    if (selectedFile?.type === 'pptx') classes.push(styles.inputFilePreviewPptx);
    if (selectedFile?.type === 'markdown') classes.push(styles.inputFilePreviewMarkdown);
    if (selectedFile?.type === 'audio') classes.push(styles.inputFilePreviewAudio);
    return classes.join(' ');
  };

  return (
    <div className={styles.inputArea}>
      <div className={`${styles.inputContainer} ${(selectedFile || isUploading) ? styles.inputContainerHasFile : styles.inputContainerNoImage}`}>
        {/* Uploading state */}
        {isUploading && (
          <div className={`${styles.inputFilePreview} ${styles.inputFileUploading}`}>
            <div className={styles.fileInfo}>
              <Loader2 size={24} className={`${styles.fileIcon} ${styles.spinning}`} />
              <div className={styles.fileDetails}>
                <span className={styles.fileName}>Uploading to storage...</span>
                <span className={styles.fileType}>Please wait</span>
              </div>
            </div>
          </div>
        )}
        
        {/* File preview (after upload) */}
        {selectedFile && !isUploading && (
          <div className={getPreviewClass()}>
            {selectedFile.type === 'image' && selectedFile.previewUrl ? (
              <img src={selectedFile.previewUrl} alt="Attached" />
            ) : (
              <div className={styles.fileInfo}>
                <FileIcon size={24} className={styles.fileIcon} />
                <div className={styles.fileDetails}>
                  <span className={styles.fileName}>{selectedFile.name}</span>
                  <span className={styles.fileType}>
                    {FILE_TYPES[selectedFile.type]?.label} • {(selectedFile.size / 1024).toFixed(0)}KB
                    {selectedFile.uploaded && ' ✓'}
                  </span>
                </div>
              </div>
            )}
            <button className={styles.inputFileRemove} onClick={onFileClear} type="button">
              <X size={14} />
            </button>
          </div>
        )}
        
        <input
          type="file"
          ref={fileInputRef}
          onChange={handleFileChange}
          style={{ display: 'none' }}
        />
        
        <div className={styles.inputRow}>
          <button 
            className={`${styles.actionBtn} ${styles.attachBtn}`}
            onClick={() => fileInputRef.current?.click()}
            disabled={disabled || isProcessing}
            title="Attach file"
          >
            <Paperclip size={20} />
          </button>
          
          <textarea
            className={styles.inputField}
            placeholder={selectedFile ? `Ask about this ${FILE_TYPES[selectedFile.type]?.label.toLowerCase()}...` : "Type a message..."}
            value={value}
            onChange={(e) => onChange(e.target.value)}
            onKeyDown={handleKeyDown}
            onPaste={handlePaste}
            rows={1}
            disabled={disabled}
          />
          
          <button className={`${styles.actionBtn} ${styles.actionBtnPrimary}`} onClick={onSend} disabled={!canSend}>
            <Send size={20} />
          </button>
        </div>
      </div>
      
      <FileTypeHints imageGenEnabled={imageGenEnabled} />
    </div>
  );
}
