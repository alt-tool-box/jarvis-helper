import React, { useRef, useEffect } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { Prism as SyntaxHighlighter } from 'react-syntax-highlighter';
import { oneDark } from 'react-syntax-highlighter/dist/esm/styles/prism';
import { MessageSquare, User, FileText, Presentation, FileCode, Music, Image } from 'lucide-react';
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

function FileAttachment({ file }) {
  if (!file) return null;
  
  const Icon = FILE_ICONS[file.type] || FileText;
  const label = FILE_LABELS[file.type] || 'File';
  const displayUrl = file.url || file.previewUrl;
  
  // For images, show the preview
  if (file.type === 'image' && displayUrl) {
    return (
      <div className={styles.transcriptImage}>
        <img src={displayUrl} alt="Uploaded" />
      </div>
    );
  }
  
  // For other file types, show an info card
  const filename = file.filename || file.name || 'File';
  
  return (
    <div className={styles.transcriptFile}>
      <Icon size={18} />
      <div className={styles.transcriptFileInfo}>
        <span className={styles.transcriptFileName}>{filename}</span>
        <span className={styles.transcriptFileType}>{label}</span>
      </div>
    </div>
  );
}

function TranscriptMessage({ role, content, file, generatedImage }) {
  const isUser = role === 'user';
  
  return (
    <div className={`${styles.transcriptMessage} ${isUser ? styles.transcriptMessageUser : styles.transcriptMessageAssistant}`}>
      <div className={styles.transcriptAvatar}>
        {isUser ? (
          <User size={16} />
        ) : (
          <img src={jarvisIcon} alt="Jarvis" className={styles.transcriptJarvisIcon} />
        )}
      </div>
      <div className={styles.transcriptBody}>
        <div className={styles.transcriptRole}>
          {isUser ? 'You' : 'Jarvis'}
        </div>
        
        {/* File attachment */}
        {file && <FileAttachment file={file} />}
        
        {/* Message content with markdown */}
        <div className={styles.transcriptContent}>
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
                      margin: '8px 0',
                      borderRadius: '6px',
                      fontSize: '0.75rem',
                    }}
                    {...props}
                  >
                    {String(children).replace(/\n$/, '')}
                  </SyntaxHighlighter>
                ) : (
                  <code className={styles.transcriptInlineCode} {...props}>
                    {children}
                  </code>
                );
              },
              table({ children }) {
                return <table className={styles.transcriptTable}>{children}</table>;
              },
              a({ href, children }) {
                return <a href={href} target="_blank" rel="noopener noreferrer" className={styles.transcriptLink}>{children}</a>;
              },
              img({ src, alt }) {
                return (
                  <div className={styles.transcriptImage}>
                    <img src={src} alt={alt || 'Image'} />
                  </div>
                );
              },
            }}
          >
            {content}
          </ReactMarkdown>
        </div>
        
        {/* Generated image */}
        {generatedImage && (
          <div className={styles.transcriptGeneratedImage}>
            <img src={generatedImage} alt="Generated" />
            <a 
              href={generatedImage} 
              download={`generated-${Date.now()}.png`}
              className={styles.transcriptDownloadBtn}
            >
              Download
            </a>
          </div>
        )}
      </div>
    </div>
  );
}

export function TranscriptPanel({ messages, isProcessing, width, onResizeStart }) {
  const messagesEndRef = useRef(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  return (
    <>
      {/* Resizer */}
      <div 
        className={styles.transcriptResizer}
        onMouseDown={onResizeStart}
      />
      
      <div className={styles.voiceTranscriptPanel} style={{ width: `${width}px` }}>
        <div className={styles.transcriptHeader}>
        <MessageSquare size={16} />
        <span>Conversation Transcript</span>
      </div>
        <div className={styles.transcriptMessages}>
        {messages.length === 0 ? (
            <div className={styles.transcriptEmpty}>
            <p>Your conversation will appear here</p>
          </div>
        ) : (
          <>
            {messages.map((msg, idx) => (
                <TranscriptMessage 
                  key={idx}
                  role={msg.role}
                  content={msg.content}
                  file={msg.file}
                  generatedImage={msg.generatedImage}
                />
            ))}
            {isProcessing && (
                <div className={`${styles.transcriptMessage} ${styles.transcriptMessageAssistant}`}>
                  <div className={styles.transcriptAvatar}>
                    <img src={jarvisIcon} alt="Jarvis" className={styles.transcriptJarvisIcon} />
                  </div>
                  <div className={styles.transcriptBody}>
                    <div className={styles.transcriptRole}>Jarvis</div>
                    <div className={styles.transcriptContent}>
                      <span className={styles.transcriptTyping}>Thinking...</span>
                    </div>
                </div>
              </div>
            )}
            <div ref={messagesEndRef} />
          </>
        )}
      </div>
    </div>
    </>
  );
}
