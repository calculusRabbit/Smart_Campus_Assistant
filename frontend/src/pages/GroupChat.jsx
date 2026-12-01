import { useEffect, useRef, useState } from "react";
import { getGroups, getGroupMessages, sendGroupMessage, getUser } from "../api";
import NavBar from "../components/NavBar";
import styles from "./GroupChat.module.css";

// turns "2026-11-30T10:15:00" into "Nov 30, 10:15 AM"
function formatTime(sentAt) {
  return new Date(sentAt).toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

// we have no pictures, so the circle shows the first letters of the name
function getInitials(name) {
  const words = name.split(" ");
  if (words.length === 1) {
    return words[0][0];
  }
  return words[0][0] + words[1][0];
}

// the messages of one group and the box to type in
function ChatWindow({ group, onSent }) {
  const user = getUser();
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const listRef = useRef(null);

  useEffect(() => {
    getGroupMessages(group.group_id).then((data) => setMessages(data));
  }, [group.group_id]);

  // scroll to the newest message
  useEffect(() => {
    listRef.current.scrollTop = listRef.current.scrollHeight;
  }, [messages]);

  async function handleSend(e) {
    e.preventDefault();
    const text = input.trim();
    if (text === "") {
      return;
    }

    const message = await sendGroupMessage(group.group_id, text);
    setMessages([...messages, message]);
    setInput("");
    // reload the chat list so it shows this message
    onSent();
  }

  let messageList = [];
  for (let i = 0; i < messages.length; i++) {
    let m = messages[i];
    let isMine = m.username === user.username;
    messageList.push(
      <div
        key={m.message_id}
        className={
          isMine ? styles.message + " " + styles.myMessage : styles.message
        }
      >
        <p className={styles.messageInfo}>
          {isMine ? "You" : m.username} · {formatTime(m.sent_at)}
        </p>
        <p
          className={
            isMine ? styles.bubble + " " + styles.myBubble : styles.bubble
          }
        >
          {m.text}
        </p>
      </div>,
    );
  }

  return (
    <div className={styles.chat}>
      <div className={styles.chatHeader}>
        <h2 className={styles.chatTitle}>{group.group_name}</h2>
        <p className={styles.chatDescription}>{group.group_description}</p>
      </div>

      {/* remove this note when the backend is connected */}
      <p className={styles.note}>
        Preview only: sample messages, nothing is saved or sent to anyone yet.
      </p>

      <div
        ref={listRef}
        className={styles.messages}
        role="log"
        aria-label="Messages"
        tabIndex={0}
      >
        {messageList}
        {messageList.length === 0 && (
          <p className={styles.empty}>No messages yet. Say hi!</p>
        )}
      </div>

      <form onSubmit={handleSend} className={styles.form}>
        <input
          className={styles.input}
          aria-label="Message"
          placeholder="Type a message..."
          maxLength={500}
          value={input}
          onChange={(e) => setInput(e.target.value)}
        />
        <button type="submit" className={styles.sendButton}>
          Send
        </button>
      </form>
    </div>
  );
}

export default function GroupChat({ goTo }) {
  const user = getUser();
  const [groups, setGroups] = useState([]);
  const [selected, setSelected] = useState(null);
  const [search, setSearch] = useState("");

  useEffect(() => {
    getGroups().then((data) => {
      setGroups(data);
      // open the first group so the page is not empty
      setSelected(data[0]);
    });
  }, []);

  function loadGroups() {
    getGroups().then((data) => setGroups(data));
  }

  // the line under the group name
  function getPreview(message) {
    if (!message) {
      return "No messages yet";
    }
    if (message.username === user.username) {
      return "You: " + message.text;
    }
    return message.username + ": " + message.text;
  }

  // only groups that match the search
  let groupButtons = [];
  for (let i = 0; i < groups.length; i++) {
    let group = groups[i];
    if (!group.group_name.toLowerCase().includes(search.toLowerCase())) {
      continue;
    }

    let isOpen = selected.group_id === group.group_id;
    groupButtons.push(
      <button
        key={group.group_id}
        className={
          isOpen
            ? styles.groupButton + " " + styles.groupOpen
            : styles.groupButton
        }
        aria-pressed={isOpen}
        title={group.group_name}
        onClick={() => setSelected(group)}
      >
        <span className={styles.avatar} aria-hidden="true">
          {getInitials(group.group_name)}
        </span>
        <span className={styles.groupText}>
          <span className={styles.groupName}>{group.group_name}</span>
          <span className={styles.preview}>
            {getPreview(group.last_message)}
          </span>
        </span>
      </button>,
    );
  }

  return (
    <div className={styles.page}>
      <NavBar goTo={goTo} />

      <div className={styles.layout}>
        <div className={styles.sidebar}>
          <h1 className={styles.listTitle}>Chats</h1>
          <input
            type="search"
            className={styles.search}
            aria-label="Search groups"
            placeholder="Search groups"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />

          <div className={styles.groupList}>
            {groupButtons}
            {groupButtons.length === 0 && (
              <p className={styles.empty}>No groups found.</p>
            )}
          </div>
        </div>

        {/* the key gives every group a fresh chat window */}
        {selected && (
          <ChatWindow
            key={selected.group_id}
            group={selected}
            onSent={loadGroups}
          />
        )}
      </div>
    </div>
  );
}
