import React, { useRef, useEffect } from 'react';
import { Loader } from 'lucide-react';
import { Message, TypingIndicator } from './Message';
import { WelcomeScreen } from './WelcomeScreen';
import { ChatInput } from './ChatInput';
import styles from './styles.module.css';

export function ChatArea({ 
  messages, 
  input, 
  setInput, 
  onSend, 
  onSuggestion,
  isConnected, 
  isProcessing,
  uploadStatus,
  selectedFile,
  onFileSelect,
  onFileClear,
  onFileUpload,
  imageGenEnabled,
  userAvatarUrl
}) {
  const messagesEndRef = useRef(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  return (
    <main className={styles.chatArea}>
      <div className={styles.messagesContainer}>
        {messages.length === 0 ? (
          <WelcomeScreen onSuggestion={onSuggestion} />
        ) : (
          <>
            {messages.map((msg, idx) => (
              <Message 
                key={idx} 
                role={msg.role} 
                content={msg.content} 
                image={msg.image} 
                file={msg.file}
                generatedImage={msg.generatedImage}
                imageSize={msg.imageSize}
                userAvatarUrl={msg.role === 'user' ? userAvatarUrl : null}
              />
            ))}
            {isProcessing && <TypingIndicator uploadStatus={uploadStatus} />}
            <div ref={messagesEndRef} />
          </>
        )}
      </div>

      <ChatInput
        value={input}
        onChange={setInput}
        onSend={onSend}
        disabled={!isConnected}
        isProcessing={isProcessing}
        selectedFile={selectedFile}
        onFileSelect={onFileSelect}
        onFileClear={onFileClear}
        onFileUpload={onFileUpload}
        imageGenEnabled={imageGenEnabled}
      />
    </main>
  );
}
