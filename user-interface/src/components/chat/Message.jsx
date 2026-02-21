import React from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { Prism as SyntaxHighlighter } from 'react-syntax-highlighter';
import { oneDark } from 'react-syntax-highlighter/dist/esm/styles/prism';
import { User, FileText, Presentation, FileCode, Music, Image } from 'lucide-react';
import jarvisIcon from '../../assets/welcome.png';
import styles from './styles.module.css';

// File type icons
const FILE_ICONS = {
  image: Image,
  pdf: FileText,
  pptx: Presentation,
  markdown: FileCode,
  audio: Music,
};

// File type labels
const FILE_LABELS = {
  image: 'Image',
  pdf: 'PDF Document',
  pptx: 'PowerPoint',
  markdown: 'Markdown',
  audio: 'Audio',
};

function FileAttachment({ file, isUser }) {
  if (!file) return null;
  
  const Icon = FILE_ICONS[file.type] || FileText;
  const label = FILE_LABELS[file.type] || 'File';
  
  // Get display URL - prefer url (MinIO) over previewUrl (blob)
  const displayUrl = file.url || file.previewUrl;
  
  // For images, show the preview
  if (file.type === 'image' && displayUrl) {
    return (
      <div className={`${styles.messageImage} ${isUser ? styles.messageImageUser : ''}`}>
        <img src={displayUrl} alt="Uploaded" />
      </div>
    );
  }
  
  // For other file types, show an info card
  const fileClasses = [styles.messageFile];
  if (file.type === 'pdf') fileClasses.push(styles.messageFilePdf);
  if (file.type === 'pptx') fileClasses.push(styles.messageFilePptx);
  if (file.type === 'markdown') fileClasses.push(styles.messageFileMarkdown);
  if (file.type === 'audio') fileClasses.push(styles.messageFileAudio);
  if (isUser) fileClasses.push(styles.messageFileUser);

  // Get filename - could be in different properties
  const filename = file.filename || file.name || 'File';

  return (
    <div className={fileClasses.join(' ')}>
      <Icon size={24} className={styles.messageFileIcon} />
      <div className={styles.messageFileInfo}>
        <span className={styles.messageFileName}>{filename}</span>
        <span className={styles.messageFileType}>{label}</span>
      </div>
    </div>
  );
}

export function Message({ role, content, image, file, generatedImage, imageSize, userAvatarUrl }) {
  const isUser = role === 'user';
  
  return (
    <div className={`${styles.message} ${isUser ? styles.messageUser : ''}`}>
      <div className={`${styles.messageAvatar} ${isUser ? styles.messageAvatarUser : styles.messageAvatarAssistant}`}>
        {role === 'assistant' ? (
          <img src={jarvisIcon} alt="Jarvis" className={styles.jarvisAvatar} />
        ) : userAvatarUrl ? (
          <img src={userAvatarUrl} alt="You" className={styles.jarvisAvatar} />
        ) : (
          <User size={20} />
        )}
      </div>
      <div className={`${styles.messageContent} ${isUser ? styles.messageContentUser : styles.messageContentAssistant}`}>
        {/* Legacy image support */}
        {image && !file && (
          <div className={`${styles.messageImage} ${isUser ? styles.messageImageUser : ''}`}>
            <img src={image} alt="Uploaded" />
          </div>
        )}
        
        {/* New file attachment display */}
        {file && <FileAttachment file={file} isUser={isUser} />}
        
        <ReactMarkdown
          remarkPlugins={[remarkGfm]}
          components={{
            code({ node, inline, className, children, ...props }) {
              const match = /language-(\w+)/.exec(className || '');
              return !inline && match ? (
                <SyntaxHighlighter
                  style={oneDark}
                  language={match[1]}
                  PreTag="div"
                  customStyle={{
                    margin: '12px 0',
                    borderRadius: '8px',
                    fontSize: '0.85rem',
                  }}
                  {...props}
                >
                  {String(children).replace(/\n$/, '')}
                </SyntaxHighlighter>
              ) : (
                <code className={styles.inlineCode} {...props}>
                  {children}
                </code>
              );
            },
            table({ children }) {
              return <table className={styles.markdownTable}>{children}</table>;
            },
            a({ href, children }) {
              return <a href={href} target="_blank" rel="noopener noreferrer" className={styles.markdownLink}>{children}</a>;
            },
          }}
        >
          {content}
        </ReactMarkdown>
        
        {/* Generated image display */}
        {generatedImage && (
          <div className={styles.generatedImage}>
            <img src={generatedImage} alt="Generated" />
            {imageSize && <span className={styles.imageSize}>{imageSize}</span>}
            <a 
              href={generatedImage} 
              download={`generated-${Date.now()}.png`}
              className={styles.downloadBtn}
            >
              Download
            </a>
          </div>
        )}
      </div>
    </div>
  );
}

export function TypingIndicator({ uploadStatus }) {
  const statusMessages = {
    uploading: '📤 Uploading to storage...',
    processing: '🔍 Analyzing file...',
    converting: '📦 Preparing file...',
    sending: '📤 Uploading file...',
  };
  
  return (
    <div className={styles.message}>
      <div className={`${styles.messageAvatar} ${styles.messageAvatarAssistant}`}>
        <img src={jarvisIcon} alt="Jarvis" className={styles.jarvisAvatar} />
      </div>
      <div className={`${styles.messageContent} ${styles.messageContentAssistant}`}>
        {uploadStatus ? (
          <div className={styles.uploadStatus}>
            <span>{statusMessages[uploadStatus] || 'Processing...'}</span>
          </div>
        ) : (
          <div className={styles.typingIndicator}>
            <div className={styles.typingDot}></div>
            <div className={styles.typingDot}></div>
            <div className={styles.typingDot}></div>
        </div>
        )}
      </div>
    </div>
  );
}
