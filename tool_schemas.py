"""The OpenAI-style JSON tool schemas Groq and Mistral need (Gemini
introspects the plain Python functions in agent_tools.py directly, via
automatic function calling, and never touches this file at all).

Split out of agent_tools.py purely to keep that file a manageable size:
this is pure declarative data (name/description/parameters dicts, one
per tool, matched up with the real function by *name* in
agent_tools.TOOL_FUNCTIONS, not by direct reference) with zero logic and
zero dependency on anything else in the project -- about a third of
agent_tools.py's own line count before this split. Every entry's
"name" must exactly match both an agent_tools.py function's real name
and its key in TOOL_FUNCTIONS -- agent_tools.py's own tests
(dev_tests/test_friday_memory.py and others) verify that stays true.

agent_tools.py imports this list as `TOOL_SCHEMAS`, unchanged from
before this split -- nothing importing agent_tools.TOOL_SCHEMAS needed
to change.
"""

TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "web_search",
            "description": (
                "Search the web for current information and return results "
                "with source links. Use for anything time-sensitive, "
                "recent, or possibly outside your training data. Runs in a "
                "hidden background browser (DuckDuckGo) -- nothing opens in "
                "the Browser panel or on the user's screen; read a result "
                "with read_webpage. For "
                "research that needs several sources, prefer browser_run_task."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "The search query."}
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "browser_navigate",
            "description": (
                "Open a page in Friday's browser panel -- the visible "
                "browser the user shares with Friday -- and wait for it to "
                "load. Friday works in his own tab, which later browser_* "
                "calls act on. Use for research/form-filling that needs a "
                "real rendered page, not just search snippets."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "url": {"type": "string", "description": "The address to go to."}
                },
                "required": ["url"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "browser_click",
            "description": "Click the first element matching a CSS or text selector on the current page.",
            "parameters": {
                "type": "object",
                "properties": {
                    "selector": {
                        "type": "string",
                        "description": "CSS selector (e.g. '#submit') or Playwright text selector (e.g. 'text=Sign in').",
                    }
                },
                "required": ["selector"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "browser_fill",
            "description": "Fill a form field (input/textarea) with text, replacing whatever was already in it.",
            "parameters": {
                "type": "object",
                "properties": {
                    "selector": {"type": "string", "description": "CSS selector for the field."},
                    "text": {"type": "string", "description": "The text to put in the field."},
                },
                "required": ["selector", "text"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "browser_select_option",
            "description": "Choose an option in a <select> dropdown, by value or visible label.",
            "parameters": {
                "type": "object",
                "properties": {
                    "selector": {"type": "string", "description": "CSS selector for the <select> element."},
                    "value": {"type": "string", "description": "The option's value or visible label text."},
                },
                "required": ["selector", "value"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "browser_press_key",
            "description": "Focus an element and press a keyboard key on it, e.g. 'Enter' to submit a search box after browser_fill.",
            "parameters": {
                "type": "object",
                "properties": {
                    "selector": {"type": "string", "description": "CSS selector of the element to focus first."},
                    "key": {"type": "string", "description": "Key name, e.g. 'Enter', 'Tab', 'Escape'."},
                },
                "required": ["selector", "key"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "browser_wait_for",
            "description": "Wait for an element to appear/become visible -- useful on JS-heavy pages that render content after the initial load.",
            "parameters": {
                "type": "object",
                "properties": {
                    "selector": {"type": "string", "description": "CSS selector to wait for."},
                    "timeout_ms": {"type": "integer", "description": "How long to wait, in milliseconds (default 5000)."},
                },
                "required": ["selector"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "browser_read_text",
            "description": "Read the visible, rendered text of the current page (or one element) -- the actual text a human would see, not raw HTML.",
            "parameters": {
                "type": "object",
                "properties": {
                    "selector": {"type": "string", "description": "CSS selector to read just one element; leave empty for the whole page."}
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "browser_get_html",
            "description": "Get the raw HTML of the current page (or one element) -- use over browser_read_text when you need actual markup (ids, classes, structure).",
            "parameters": {
                "type": "object",
                "properties": {
                    "selector": {"type": "string", "description": "CSS selector for one element's outerHTML; leave empty for the whole page."}
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "browser_get_links",
            "description": "List every link on the current page (href + visible text) -- useful for research/crawling.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "browser_evaluate",
            "description": "Run JavaScript in the current page and return its result -- for anything the other browser_* tools don't cover directly (computed styles, element state, custom DOM queries).",
            "parameters": {
                "type": "object",
                "properties": {
                    "script": {"type": "string", "description": "A JS expression or function body to evaluate."}
                },
                "required": ["script"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "browser_get_console_logs",
            "description": "Return the browser's own console output (console.log/warn/error and uncaught JS exceptions) captured since the last browser_navigate call -- the mechanical way to check for real console errors.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "browser_screenshot",
            "description": "Save a screenshot of the current page (into the open IDE workspace if one is open, otherwise a fallback folder). Returns the saved file's path.",
            "parameters": {
                "type": "object",
                "properties": {
                    "filename": {"type": "string", "description": "Optional file name; a timestamped default is used if omitted."}
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "browser_go_back",
            "description": "Go back to the previous page in the browser's history.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "browser_current_state",
            "description": "Report whether Friday's browser panel is open, which page is on screen (Friday's tab or the user's), and the open tabs -- check before assuming browser_click/browser_fill/etc. have anything to act on.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "browser_close",
            "description": "Close Friday's own tab in the browser panel (the user's tabs and the panel stay open). The next browser_navigate opens a fresh tab.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "browser_search",
            "description": (
                "Search the web with DuckDuckGo in Friday's browser panel "
                "(the user watches the results page) and return the top "
                "results with links. Open one with browser_navigate and read "
                "it with browser_read_text."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "What to search for."}
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "browser_login",
            "description": (
                "Sign in to a website in Friday's browser panel. Uses the login "
                "saved in the user's Profile (Settings > Profile > Web passwords) "
                "-- the password goes straight from the encrypted vault into the "
                "page and you never see it. If there's no saved login (or it no "
                "longer works) it asks the user to sign in in the browser, waits "
                "for them (up to 5 minutes) and saves what they typed to their "
                "Profile. Two-factor codes and captchas are handed to the user "
                "too. Use this whenever a task needs the user signed in -- never "
                "type passwords with browser_fill and never ask for a password in chat."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "site": {"type": "string", "description": "The website, e.g. 'github.com'. Opened first if Friday's tab isn't on it. Empty = the site already open in Friday's tab."},
                    "username": {"type": "string", "description": "Which saved account to use when the user has more than one for the site."},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_saved_logins",
            "description": "List the websites the user has saved logins for in Settings > Profile > Web passwords, with account names (passwords are never shown).",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "browser_run_task",
            "description": (
                "Do a whole web task with Friday's Browser Act Script -- the preferred "
                "way to handle anything on the web that takes more than one step. Friday "
                "picks the kind and effort himself: Look up (one fact, hidden browser, "
                "Quick), Research and compare (several cited sources, Deep), Do on a site "
                "(sign in, fill forms, create, post -- the visible Browser panel, Guided), "
                "Check a web page (does it load/work, console errors -- visible panel, "
                "Guided). It plans, does one action at a time, checks the page after each, "
                "retries failed steps up to twice, signs in only with saved logins, and "
                "stops after 30 steps to ask whether to continue. It PAUSES to ask the user "
                "before submitting any form, paying, buying, sending messages/emails, "
                "posting publicly, deleting, changing account settings or accepting terms, "
                "and when a detail is missing: ask the user exactly that question, then "
                "call this tool again with resume_id and their answer."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "task": {"type": "string", "description": "The web task in full, in the user's words (keep 'go deep' / 'just do it quickly' if they said it)."},
                    "effort": {"type": "string", "enum": ["auto", "quick", "guided", "deep"], "description": "auto (default, Friday decides) or the effort the user asked for."},
                    "resume_id": {"type": "string", "description": "To continue a paused task: the id it gave."},
                    "answer": {"type": "string", "description": "With resume_id: the user's answer, in their words."},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_current_datetime",
            "description": "Get the current local date, time, and day of the week.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read and return the text content of a file on disk.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Absolute or relative filesystem path to the file to read.",
                    }
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "Create a new file or overwrite an existing one with the given text content.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Absolute or relative filesystem path to write to.",
                    },
                    "content": {
                        "type": "string",
                        "description": "The full text content to write to the file.",
                    },
                },
                "required": ["path", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "edit_file",
            "description": "Edit an existing file by replacing the first occurrence of some exact text with new text.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Absolute or relative filesystem path to the file to edit.",
                    },
                    "old_text": {
                        "type": "string",
                        "description": "The exact text to search for (first occurrence is replaced).",
                    },
                    "new_text": {
                        "type": "string",
                        "description": "The text to replace it with.",
                    },
                },
                "required": ["path", "old_text", "new_text"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_directory",
            "description": "List the files and subfolders inside a directory.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Absolute or relative filesystem path to the directory to list. Defaults to the current directory.",
                    }
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_calendar_events",
            "description": "List upcoming events from the user's Google Calendar.",
            "parameters": {
                "type": "object",
                "properties": {
                    "max_results": {
                        "type": "integer",
                        "description": "Maximum number of events to return (default 10).",
                    },
                    "days_ahead": {
                        "type": "integer",
                        "description": "Only include events starting within this many days from now (default 30).",
                    },
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_calendar_event",
            "description": "Create a new event on the user's Google Calendar.",
            "parameters": {
                "type": "object",
                "properties": {
                    "summary": {"type": "string", "description": "Short title of the event."},
                    "start_iso": {
                        "type": "string",
                        "description": "Start date/time in ISO 8601 format, e.g. 2026-10-01T15:00:00.",
                    },
                    "end_iso": {
                        "type": "string",
                        "description": "End date/time in ISO 8601 format, e.g. 2026-10-01T16:00:00.",
                    },
                    "description": {
                        "type": "string",
                        "description": "Optional longer description of the event.",
                    },
                    "timezone_name": {
                        "type": "string",
                        "description": "Optional IANA timezone name, e.g. Africa/Lagos. Defaults to UTC if omitted.",
                    },
                },
                "required": ["summary", "start_iso", "end_iso"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "remember",
            "description": (
                "Save something worth remembering long-term about the "
                "user -- a fact, a stated preference, a one-off note -- "
                "so it can be recalled automatically in later "
                "conversations, even ones that never explicitly ask to "
                "look it up."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "text": {
                        "type": "string",
                        "description": (
                            "The thing to remember, written as a clear, "
                            "self-contained statement."
                        ),
                    },
                    "category": {
                        "type": "string",
                        "description": "A short label, e.g. 'fact' or 'preference'. Defaults to 'fact'.",
                    },
                },
                "required": ["text"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "recall",
            "description": (
                "Search Friday's long-term memory for anything relevant "
                "to a query, by meaning rather than exact wording."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "What to search memory for."}
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "forget",
            "description": (
                "Delete a saved memory, by its exact number or by "
                "searching its text."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "which": {
                        "type": "string",
                        "description": "A memory id, or text to search for among saved memories.",
                    }
                },
                "required": ["which"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "add_task",
            "description": "Add a task to the user's to-do list (the To-do panel shows it live). Use it whenever the user mentions something to do, a reminder or a deadline. A due time rings a reminder through the panel clock.",
            "parameters": {
                "type": "object",
                "properties": {
                    "text": {
                        "type": "string",
                        "description": "What the task is, short."
                    },
                    "due": {
                        "type": "string",
                        "description": "Optional due date/time in the user's words or ISO: 'today', 'tomorrow 5pm', 'friday', 'in 2 hours', '24 Nov 9:30', '2026-11-30 17:00'."
                    },
                    "list_name": {
                        "type": "string",
                        "description": "Which list, e.g. 'Work', 'Personal' or 'Shopping' (default: the first list). A list that doesn't exist yet is created."
                    },
                    "priority": {
                        "type": "string",
                        "description": "'high', 'medium', 'low' or '' (none)."
                    },
                    "notes": {
                        "type": "string",
                        "description": "Optional details."
                    },
                    "subtask_of": {
                        "type": "string",
                        "description": "Make it a subtask of this task (its number or words from its title)."
                    }
                },
                "required": [
                    "text"
                ]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "list_tasks",
            "description": "List the user's to-do tasks, grouped, with numbers, lists, due dates, priorities and subtask progress.",
            "parameters": {
                "type": "object",
                "properties": {
                    "status": {
                        "type": "string",
                        "description": "'pending' (default; to do + in progress), 'in progress' (only started ones), 'done' or 'all'."
                    },
                    "list_name": {
                        "type": "string",
                        "description": "Only this list, e.g. 'Work'."
                    },
                    "view": {
                        "type": "string",
                        "description": "'today' (overdue + due today), 'planned' (everything with a date) or '' for the normal listing."
                    }
                },
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "complete_task",
            "description": "Tick a task off (its subtasks too), by its number or words from its title. If several match, it lists them so you can ask which one.",
            "parameters": {
                "type": "object",
                "properties": {
                    "which": {
                        "type": "string",
                        "description": "A task number ('12' or '#12') or words from its title."
                    },
                    "undo": {
                        "type": "boolean",
                        "description": "True puts a done task back on the list instead."
                    }
                },
                "required": [
                    "which"
                ]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "delete_task",
            "description": "Delete a task outright (with its subtasks), as opposed to ticking it off, by its number or words from its title.",
            "parameters": {
                "type": "object",
                "properties": {
                    "which": {
                        "type": "string",
                        "description": "A task number or words from its title (pending or done)."
                    }
                },
                "required": [
                    "which"
                ]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "update_task",
            "description": "Change a task: rename it, move it between the board's columns (to do / in progress / done), move or clear its due date, move it to another list, set its priority, notes or reminder. Only the fields you pass change.",
            "parameters": {
                "type": "object",
                "properties": {
                    "which": {
                        "type": "string",
                        "description": "The task number or words from its title."
                    },
                    "text": {
                        "type": "string",
                        "description": "A new title."
                    },
                    "due": {
                        "type": "string",
                        "description": "A new due date/time ('tomorrow 9am', 'friday', ...) or 'none' to clear it."
                    },
                    "list_name": {
                        "type": "string",
                        "description": "Move it to this list."
                    },
                    "priority": {
                        "type": "string",
                        "description": "'high', 'medium', 'low' or 'none'."
                    },
                    "notes": {
                        "type": "string",
                        "description": "New notes ('none' clears them)."
                    },
                    "remind": {
                        "type": "string",
                        "description": "'on' or 'off': ring at the due time or not."
                    },
                    "status": {
                        "type": "string",
                        "description": "Move it to a board column: 'to do', 'in progress' (the user started it) or 'done'."
                    }
                },
                "required": [
                    "which"
                ]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "manage_task_lists",
            "description": "Show or manage the to-do lists (e.g. Personal, Work, Groceries): show them with open-task counts, add, rename, delete (deletes its tasks too; confirm with the user first) or clear_completed.",
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "description": "'show' (default), 'add', 'rename', 'delete' or 'clear_completed'."
                    },
                    "name": {
                        "type": "string",
                        "description": "The list to act on (or the new list's name for 'add'; empty with clear_completed = every list)."
                    },
                    "new_name": {
                        "type": "string",
                        "description": "The new name, for 'rename'."
                    }
                },
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "agent_mode_on",
            "description": (
                "Turn on Agent Mode: opens the bundled IDE so code can be "
                "written live. Call this when the user asks to start "
                "coding, build a project, or says something like 'turn on "
                "agent mode' / 'open the IDE'."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "folder": {
                        "type": "string",
                        "description": "Optional name or path of an existing folder to open right away instead of starting empty.",
                    }
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "open_app",
            "description": (
                "Opens one of Friday's own panels -- Browser, To-do, "
                "Settings, Chat, Profile, Image Generation, or Video "
                "Generation -- as one of his tracked panels, the same way "
                "opening the IDE already is: Friday opens it, remembers it "
                "as his, and it can later be minimized into a small pill "
                "under his floating circle. It does not simulate it inside "
                "the IDE. Browser is Friday's own built-in web browser "
                "(tabs, history, DuckDuckGo search) that the user and Friday "
                "share; 'open the browser', 'open a browser' and 'open "
                "chrome' all mean this one (pass url to open a page in it). "
                "All of Friday's web work happens in it -- web_search, the "
                "browser_* tools and the IDE's Open in Browser. There is no "
                "Chrome or Calculator panel any more. "
                "To-do is the user's to-do list (lists, subtasks, due dates, "
                "priorities, reminders); 'open notepad'/'my notes' open it too "
                "(Notepad was replaced). To add or change tasks use add_task / "
                "update_task / complete_task -- opening the panel is only for "
                "showing it. "
                "Settings lists every AI model/API key Friday knows about "
                "by faculty, with masked keys and a live connectivity "
                "check -- open it for anything about managing Friday's AI "
                "providers or API keys, e.g. 'open settings', 'show me the "
                "AI model settings', 'check my API keys'. Chat is a "
                "complete local chat surface. Video "
                "Generation is a complete local motion "
                "panel that can render deterministic GIF/MP4 motion "
                "studies; callers must describe those renders as local "
                "renderer output, not AI video. Profile and Image "
                "Generation remain honest UI-only shells with no live "
                "profile/image backend."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {
                        "type": "string",
                        "description": (
                            "Which app to open -- 'browser', 'todo', "
                            "'settings', 'chat', 'profile', "
                            "'image_gen', or 'video_gen'."
                        ),
                    },
                    "url": {
                        "type": "string",
                        "description": "Browser only -- a web address (or search words) to open (a new tab if the Browser is already open).",
                    },
                    "content": {
                        "type": "string",
                        "description": "Optional: for To-do, each line becomes a task; draft text for Chat or Video Generation.",
                    },
                },
                "required": ["name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_open_apps",
            "description": (
                "Lists every top-level panel Friday currently has open -- "
                "the IDE (if open) plus any native apps he's launched on "
                "command -- and whether each is minimized. Call this "
                "before acting on an ambiguous 'minimize that'/'close that' "
                "so you check what's actually open instead of guessing."
            ),
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "minimize_app",
            "description": (
                "Minimizes one of Friday's open top-level panels (the IDE "
                "or a native app he opened) into a small pill under his "
                "floating circle, while the real window quietly minimizes "
                "to the taskbar. Pass 'all' to minimize everything open. "
                "If the name is ambiguous or matches nothing, this says so "
                "instead of guessing."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "which": {
                        "type": "string",
                        "description": "Which panel to minimize, or 'all'.",
                    }
                },
                "required": ["which"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "restore_app",
            "description": (
                "Restores one of Friday's minimized top-level panels back "
                "to its normal small/default size (not maximized). Pass "
                "'all' to restore everything minimized."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "which": {
                        "type": "string",
                        "description": "Which panel to restore, or 'all'.",
                    }
                },
                "required": ["which"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "maximize_app",
            "description": (
                "Maximizes one of Friday's open panels so it fills exactly "
                "the IDE's own window size/position (the IDE's current "
                "size is the reference every panel maximizes to fit). Only "
                "one panel can be maximized/active at a time -- maximizing "
                "one shrinks whichever other panel was previously "
                "maximized back to its normal size and brings the new one "
                "to the front. Pass 'ide' to make the IDE the active panel "
                "again. Needs the IDE open (there's nothing to size-match "
                "otherwise)."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "which": {
                        "type": "string",
                        "description": "Which panel to maximize, or 'ide'.",
                    }
                },
                "required": ["which"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "close_app",
            "description": (
                "Closes one of Friday's open top-level panels (the IDE or "
                "a native app he opened). Pass 'all' to close everything "
                "open. Ambiguous or no-match names are refused with an "
                "explanation instead of guessing."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "which": {
                        "type": "string",
                        "description": "Which panel to close, or 'all'.",
                    }
                },
                "required": ["which"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "agent_mode_off",
            "description": "Turn off Agent Mode: closes the IDE. Call this when the user says something like 'close agent mode' / 'close the IDE'.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_open_folder",
            "description": "Open an existing folder in the IDE (turns Agent Mode on first if it isn't already).",
            "parameters": {
                "type": "object",
                "properties": {
                    "folder": {
                        "type": "string",
                        "description": "Name or path of the folder to open, e.g. 'my-project' or a full path.",
                    }
                },
                "required": ["folder"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_create_file",
            "description": "Create a new file inside the IDE's open workspace, visible live in its Explorer (Agent Mode must be on). Refuses to overwrite an existing file -- use ide_write_file for that.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Path relative to the folder currently open in the IDE.",
                    },
                    "content": {
                        "type": "string",
                        "description": "Text content for the new file.",
                    },
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_write_file",
            "description": "Create or overwrite a file inside the IDE's open workspace, visible live in its editor (Agent Mode must be on).",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Path relative to the folder currently open in the IDE.",
                    },
                    "content": {
                        "type": "string",
                        "description": "The full text content to write.",
                    },
                },
                "required": ["path", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_edit_file",
            "description": "Edit a file already inside the IDE's open workspace by replacing the first occurrence of some exact text (Agent Mode must be on).",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Path relative to the folder currently open in the IDE.",
                    },
                    "old_text": {
                        "type": "string",
                        "description": "The exact text to search for (first occurrence is replaced).",
                    },
                    "new_text": {
                        "type": "string",
                        "description": "The text to replace it with.",
                    },
                },
                "required": ["path", "old_text", "new_text"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_create_folder",
            "description": "Create a new folder inside the IDE's open workspace, visible live in its Explorer (Agent Mode must be on).",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Path relative to the folder currently open in the IDE, e.g. 'src/utils'.",
                    }
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_read_file",
            "description": "Read a file's content from inside the IDE's open workspace (Agent Mode must be on).",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Path relative to the folder currently open in the IDE.",
                    }
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_list_folder",
            "description": "List files and subfolders inside a folder in the IDE's open workspace (Agent Mode must be on).",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Path relative to the folder currently open in the IDE. Defaults to the workspace root.",
                    }
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_workspace_tree",
            "description": "List every file in the IDE's currently open workspace, as workspace-relative paths (Agent Mode must be on).",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_exists",
            "description": "Check whether a file or folder exists inside the IDE's open workspace (Agent Mode must be on).",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Path relative to the folder currently open in the IDE.",
                    }
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_rename",
            "description": "Rename a file or folder inside the IDE's open workspace, visible live in its Explorer (Agent Mode must be on).",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Path, relative to the open folder, of the file/folder to rename.",
                    },
                    "new_name": {
                        "type": "string",
                        "description": "The new name.",
                    },
                },
                "required": ["path", "new_name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_copy",
            "description": "Copy a file or folder inside the IDE's open workspace, visible live in its Explorer (Agent Mode must be on).",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Path, relative to the open folder, of the file/folder to copy.",
                    },
                    "destination_folder": {
                        "type": "string",
                        "description": "Folder (relative to the open folder) to copy it into.",
                    },
                },
                "required": ["path", "destination_folder"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_move",
            "description": "Move a file or folder inside the IDE's open workspace, visible live in its Explorer (Agent Mode must be on).",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Path, relative to the open folder, of the file/folder to move.",
                    },
                    "destination_folder": {
                        "type": "string",
                        "description": "Folder (relative to the open folder) to move it into.",
                    },
                },
                "required": ["path", "destination_folder"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_search_workspace",
            "description": "Search for a plain-text string across every file in the IDE's open workspace (or a subfolder of it), same as the IDE's own Search sidebar (Agent Mode must be on).",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "The text to search for (case-insensitive, no regex).",
                    },
                    "scope": {
                        "type": "string",
                        "description": "Folder to search within, relative to the open workspace. Defaults to the whole workspace.",
                    },
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_analyze_file_for_deletion",
            "description": (
                "Read a file and check the rest of the IDE's open workspace for anything "
                "that still references it — required before Friday may delete it (Agent "
                "Mode must be on). Always call this before ide_delete_file. If it comes "
                "back clean (no references, clearly dead/leftover content), proceed with "
                "ide_delete_file and narrate what was removed — no need to wait for a "
                "reply for routine cleanup. If references are found or it's ambiguous, "
                "stop and get the user's explicit go-ahead first."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Path, relative to the open workspace folder, of the file to consider deleting.",
                    },
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_delete_file",
            "description": (
                "Delete a single file from the IDE's open workspace — only after "
                "ide_analyze_file_for_deletion was just called for this exact, unchanged "
                "file (Agent Mode must be on). Moves the file to a recoverable trash "
                "folder, never a permanent delete. For routine cleanup of dead/leftover "
                "files with no outside references, go ahead without asking first; stop "
                "and ask if the analysis found references or ambiguity."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Path, relative to the open workspace folder, of the file to delete. Must be a single file, never a folder (use ide_delete_folder for that).",
                    },
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_analyze_folder_for_deletion",
            "description": (
                "Inventory a folder and check the rest of the IDE's open workspace for "
                "anything that still references files inside it — required before Friday "
                "may delete it (Agent Mode must be on). Always call this before "
                "ide_delete_folder. Refuses on the workspace root and on project "
                "infrastructure folders (.git, node_modules, a venv, build/cache output) "
                "regardless of what the reference search finds. If it comes back clean, "
                "proceed with ide_delete_folder and narrate what was removed — no need to "
                "wait for a reply for routine cleanup. If references are found or it's "
                "ambiguous, stop and get the user's explicit go-ahead first."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Path, relative to the open workspace folder, of the folder to consider deleting.",
                    },
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_delete_folder",
            "description": (
                "Delete a whole folder from the IDE's open workspace — only after "
                "ide_analyze_folder_for_deletion was just called for this exact, "
                "unchanged folder (Agent Mode must be on). Moves the entire folder to a "
                "recoverable trash folder, never a permanent delete. For routine cleanup "
                "of dead/leftover folders with no outside references, go ahead without "
                "asking first; stop and ask if the analysis found references or "
                "ambiguity."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Path, relative to the open workspace folder, of the folder to delete. Must be a folder, never a single file (use ide_delete_file for that).",
                    },
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_run_file",
            "description": "Run the file open in the IDE's active editor tab, same as pressing F5 in the IDE (Agent Mode must be on).",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_run_project",
            "description": "Start the IDE's detected project run/dev-server task, same as Ctrl+F5 in the IDE (Agent Mode must be on).",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_build_project",
            "description": "Run the IDE's detected project build task (Agent Mode must be on).",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_stop_task",
            "description": "Stop whatever build/run task is currently running in the IDE (Agent Mode must be on).",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_get_terminal_output",
            "description": "Read everything currently shown in the IDE's integrated terminal panel (Agent Mode must be on).",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_run_terminal_command",
            "description": "Run a shell command in the IDE's own integrated terminal, visibly, and wait for it to finish (Agent Mode must be on). Use this for installs, test runs, git commands, or anything else you'd normally type into a terminal.",
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {
                        "type": "string",
                        "description": "The shell command to run, e.g. 'python -m pip install requests'.",
                    },
                    "timeout_seconds": {
                        "type": "number",
                        "description": "How long to wait before returning partial output. Defaults to 60 seconds.",
                    },
                },
                "required": ["command"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_clone_repository",
            "description": "Clone a Git repository and open it as the IDE's workspace (Agent Mode must be on). Runs git clone visibly in the integrated terminal, waits for it to finish, then opens the cloned folder.",
            "parameters": {
                "type": "object",
                "properties": {
                    "url": {
                        "type": "string",
                        "description": "The repository's clone URL, e.g. 'https://github.com/someuser/somerepo.git'.",
                    },
                    "destination_folder": {
                        "type": "string",
                        "description": "Optional existing folder to clone into (the repo gets its own new folder inside it). Defaults to the user's home folder.",
                    },
                },
                "required": ["url"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_set_theme",
            "description": "Switch the IDE's whole color theme (Agent Mode must be on).",
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {"type": "string", "enum": ["grey", "black", "white"],
                             "description": "The theme to switch to."},
                },
                "required": ["name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_toggle_view",
            "description": "Show/hide a part of the IDE's layout, same as the View menu or the sidebar/panel toggle icons (Agent Mode must be on).",
            "parameters": {
                "type": "object",
                "properties": {
                    "panel": {"type": "string", "enum": ["sidebar", "terminal", "minimap"],
                              "description": "Which part of the layout to toggle."},
                },
                "required": ["panel"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_show_sidebar",
            "description": (
                "Switch which view the IDE's side bar is showing, same as clicking an Activity Bar "
                "icon (Agent Mode must be on). Unlike ide_toggle_view this always makes the side bar "
                "visible and showing that view, never hides it."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "view": {"type": "string", "enum": ["explorer", "search", "git", "run", "extensions"],
                             "description": (
                                 "\"explorer\" (file tree), \"search\" (search-in-files), \"git\" "
                                 "(Source Control -- read-only status list + Initialize Repository), "
                                 "\"run\" (Run and Debug -- just a Run File shortcut, no real debugger), "
                                 "or \"extensions\" (a static, non-functional example list)."
                             )},
                },
                "required": ["view"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_open_in_browser",
            "description": "Open the current HTML file, or the IDE's currently running dev server, in Friday's own Browser panel (a new tab), same as Run > Open in Browser (Agent Mode must be on). Then test or read the page there with the browser_* tools.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_clear_terminal",
            "description": "Clear the IDE's terminal/output panel, same as Terminal > Clear Terminal (Agent Mode must be on).",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_list_tasks",
            "description": (
                "List every run/build/test task auto-detected for the open workspace (npm scripts, "
                "pytest, cargo, make targets, Docker, and more depending on the folder), the same "
                "list Run > Tasks... shows (Agent Mode must be on). Use ide_run_task with one of "
                "these exact labels to run a specific one."
            ),
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_run_task",
            "description": (
                "Run one specific auto-detected task by name (an npm script, a Makefile target, "
                "pytest, cargo build, ...), streaming its output into the IDE's terminal panel "
                "(Agent Mode must be on). Call ide_list_tasks first to see the exact labels -- "
                "ide_run_file/ide_run_project/ide_build_project only cover the single most obvious "
                "run/build task, not every task a project can have."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "label": {"type": "string",
                              "description": "The task's exact label from ide_list_tasks, or a distinctive fragment of it."},
                },
                "required": ["label"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_zoom",
            "description": "Change the editor's font size, same as Ctrl+=/Ctrl+-/Ctrl+0 (Agent Mode must be on).",
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["in", "out", "reset"],
                               "description": "Zoom in, zoom out, or reset to default."},
                },
                "required": ["action"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_set_opacity",
            "description": "Make the IDE window more see-through or more solid, same as Ctrl+Shift+-/Ctrl+Shift+= (Agent Mode must be on).",
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["more_transparent", "more_opaque"],
                               "description": "Which direction to adjust opacity."},
                },
                "required": ["action"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_toggle_always_on_top",
            "description": "Toggle whether the IDE window stays above every other window (Agent Mode must be on).",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_toggle_maximize",
            "description": "Maximize the IDE window, or restore it if already maximized (Agent Mode must be on).",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_undo",
            "description": "Undo the last edit in the IDE's active editor tab, same as Ctrl+Z (Agent Mode must be on).",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_redo",
            "description": "Redo the last undone edit in the IDE's active editor tab, same as Ctrl+Y (Agent Mode must be on).",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_editor_action",
            "description": "Perform a basic editing action in the IDE's active editor tab, same as the Edit/Selection menu (Agent Mode must be on).",
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {"type": "string",
                               "enum": ["cut", "copy", "paste", "select_all",
                                        "duplicate_line", "move_line_up",
                                        "move_line_down"],
                               "description": "Which editing action to perform."},
                },
                "required": ["action"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_goto_line",
            "description": "Move the cursor to a specific line number in the IDE's active editor tab, same as Ctrl+G (Agent Mode must be on).",
            "parameters": {
                "type": "object",
                "properties": {
                    "line": {"type": "integer", "description": "The 1-based line number to jump to."},
                },
                "required": ["line"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_find_replace",
            "description": "Find (and optionally replace) text in the IDE's active editor tab, same as Ctrl+F / Ctrl+H (Agent Mode must be on). Works on the live, possibly-unsaved buffer — use ide_edit_file instead for edits that should also be saved straight to disk.",
            "parameters": {
                "type": "object",
                "properties": {
                    "find_text": {"type": "string", "description": "The text to search for in the currently open file."},
                    "replace_text": {"type": "string", "description": "If given, replaces matches with this text."},
                    "replace_all": {"type": "boolean", "description": "If true (and replace_text was given), replace every match."},
                },
                "required": ["find_text"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_open_file",
            "description": (
                "Open (or bring to the front, if already open) a file as a real, visible tab in "
                "the IDE's editor, same as double-clicking it in the Explorer (Agent Mode must be "
                "on). Use this whenever a human would expect to actually see the file appear on "
                "screen -- ide_read_file only returns text into the conversation and never touches "
                "the UI. Handles text files, images, and PDFs."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Path, relative to the open workspace (or absolute), of the file to open."},
                    "line": {"type": "integer", "description": "If given (and the file is text), jump to this 1-based line number once open."},
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_switch_tab",
            "description": (
                "Switch focus to an already-open tab without closing anything else (Agent Mode "
                "must be on). Call ide_list_open_tabs first if unsure what's open."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "which": {"type": "string",
                              "description": "The name/path of the open tab, or its 1-based position among currently open tabs."},
                },
                "required": ["which"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_get_active_tab_content",
            "description": (
                "Read the currently active editor tab's content exactly as it looks on screen "
                "right now, including any unsaved edits the human has typed but not saved yet "
                "(Agent Mode must be on). Use instead of ide_read_file to see live, unsaved changes."
            ),
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_save_file",
            "description": (
                "Save the currently active editor tab to disk, same as Ctrl+S -- captures the "
                "human's live, unsaved typing exactly as it appears on screen (Agent Mode must be "
                "on). Use ide_write_file instead if you already know the exact content you want on "
                "disk and there's no in-progress human edit to preserve."
            ),
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_save_all",
            "description": "Save every open tab that has unsaved changes and a known file path, same as File > Save All (Agent Mode must be on).",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_list_open_tabs",
            "description": (
                "List every tab currently open in the IDE's editor, with its name, path, "
                "unsaved-changes status, and which one is active (Agent Mode must be on). "
                "Call this before closing/acting on \"a tab\"/\"the file\" whenever the user "
                "didn't say which one and more than one is open."
            ),
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_get_backend_skill",
            "description": (
                "Load Friday's professional backend operating standard "
                "(BACKEND_SKILL.md) -- API design, data flow, auth, error "
                "handling, validation. Call this once near the start of "
                "any real backend build or meaningful backend change, "
                "before writing code. May not exist in this install yet "
                "(returns a plain message saying so, not an error) if the "
                "user hasn't supplied it -- proceed with "
                "development_skill.md's general standard until it is."
            ),
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_get_storage_skill",
            "description": (
                "Load Friday's professional storage/database operating "
                "standard (STORAGE_SKILL.md) -- schema design, migrations, "
                "query/indexing discipline, data integrity, validation. "
                "Call this once near the start of any real storage/database "
                "build or schema change, before writing code. May not "
                "exist in this install yet (returns a plain message saying "
                "so, not an error) if the user hasn't supplied it -- "
                "proceed with development_skill.md's general standard "
                "until it is."
            ),
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_progress_update",
            "description": (
                "Tell the user in the IDE chat what you're doing right now: "
                "1-3 plain first-person sentences -- what you're about to do "
                "and why, what you noticed in the last results (an error, a "
                "missing tool, a surprise), and how you'll check it. Call it "
                "in the SAME turn as the action calls it describes, never on "
                "a turn of its own. No code, no file lists -- each action "
                "already shows under your message."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "message": {
                        "type": "string",
                        "description": "The update, in plain sentences.",
                    },
                },
                "required": ["message"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_report_build_status",
            "description": (
                "Update the IDE chat panel's persistent build-status "
                "checklist for one phase of a multi-layer development "
                "task -- a small always-visible block in the chat panel "
                "the user can glance at to see where a build actually is, "
                "not another scrolling bubble. Call at the start of each "
                "phase (status='in_progress'), the moment it actually "
                "finishes (status='done'), and immediately if something "
                "stops it (status='blocked') -- not after every file."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "phase": {
                        "type": "string",
                        "enum": ["frontend", "backend", "storage"],
                        "description": "Which layer this update is about.",
                    },
                    "status": {
                        "type": "string",
                        "enum": ["in_progress", "done", "blocked"],
                        "description": "The phase's new status.",
                    },
                    "detail": {
                        "type": "string",
                        "description": (
                            "Optional short note shown next to the phase "
                            "(a one-line plan, summary, or blocker reason)."
                        ),
                    },
                },
                "required": ["phase", "status"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_close_tab",
            "description": (
                "Close one or more open editor tabs (Agent Mode must be on). `which` can be "
                "\"current\", \"all\", \"others\", or the name/path of one specific open tab "
                "(call ide_list_open_tabs first if unsure what's open)."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "which": {"type": "string",
                              "description": "\"current\", \"all\", \"others\", or a specific open tab's name/path."},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_reveal_in_file_manager",
            "description": "Open the OS's native file explorer/finder with a file or folder selected, same as the Explorer's 'Reveal in File Explorer' (Agent Mode must be on).",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Path (relative to the open workspace, or absolute) of the file/folder to reveal."},
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_open_in_integrated_terminal",
            "description": "Open the IDE's terminal panel with its working directory set to a given folder, same as the Explorer's 'Open in Integrated Terminal' (Agent Mode must be on).",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Folder (relative to the open workspace, or absolute) to set as the terminal's working directory."},
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_copy_path",
            "description": "Copy a file or folder's filesystem path to the clipboard, same as the Explorer's 'Copy Path' / 'Copy Relative Path' (Agent Mode must be on).",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Path (relative to the open workspace, or absolute) whose path should be copied."},
                    "relative": {"type": "boolean", "description": "If true, copy the path relative to the workspace root instead of the absolute path."},
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_git_init",
            "description": "Initialize a new Git repository in the IDE's open workspace, same as the Source Control panel's 'Initialize Repository' button (Agent Mode must be on).",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_git_status",
            "description": "Show which files are changed/staged/untracked in the IDE's open workspace, same as the Source Control panel (Agent Mode must be on).",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_git_add",
            "description": "Stage file(s) for commit (Agent Mode must be on).",
            "parameters": {
                "type": "object",
                "properties": {
                    "paths": {"type": "string", "description": "Space-separated paths to stage, relative to the workspace. Leave empty to stage every changed file."},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_git_commit",
            "description": "Commit every currently staged change (Agent Mode must be on).",
            "parameters": {
                "type": "object",
                "properties": {
                    "message": {"type": "string", "description": "The commit message."},
                },
                "required": ["message"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_git_push",
            "description": "Push commits to a remote (Agent Mode must be on).",
            "parameters": {
                "type": "object",
                "properties": {
                    "remote": {"type": "string", "description": "The remote name. Defaults to 'origin'."},
                    "branch": {"type": "string", "description": "The branch to push. Defaults to the current branch."},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_git_pull",
            "description": "Pull and merge changes from a remote (Agent Mode must be on).",
            "parameters": {
                "type": "object",
                "properties": {
                    "remote": {"type": "string", "description": "The remote name. Defaults to 'origin'."},
                    "branch": {"type": "string", "description": "The branch to pull. Defaults to the current branch."},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_git_branch",
            "description": "List branches, or create a new one (Agent Mode must be on).",
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "Leave empty to list every branch. Give a name to create a new branch (without switching to it)."},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_git_checkout",
            "description": "Switch to a branch, optionally creating it first (Agent Mode must be on).",
            "parameters": {
                "type": "object",
                "properties": {
                    "branch": {"type": "string", "description": "The branch name to switch to."},
                    "create": {"type": "boolean", "description": "If true, create the branch before switching to it."},
                },
                "required": ["branch"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_run_act_script",
            "description": (
                "Runs Friday's ACT Script system on a task that's too deep for a single "
                "model call (Agent Mode must be on). Use for dependent multi-step "
                "builds/refactors/migrations (Sequential Rotation), breadth/research "
                "questions or debugging hypotheses needing independent takes merged "
                "into one (Fan-Out), or whole-artifact writing benefiting from "
                "drafting + cold critique + revision (Debate). Rotates Friday's real "
                "providers (Gemini/Groq/Mistral) so review/critique never comes from "
                "the same model that produced the work. Can take a while -- only use "
                "for tasks that actually warrant it."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "task_description": {
                        "type": "string",
                        "description": "The task, in full -- the same level of detail you'd want a careful coworker to have before starting.",
                    },
                    "mode": {
                        "type": "string",
                        "description": "\"auto\" (default, classifies the task itself) or force one of \"sequential\", \"fan_out\", \"debate\".",
                    },
                },
                "required": ["task_description"],
            },
        },
    },
    # -- follow-up 14: background research + Friday's access to his panels --
    {'type': 'function',
      'function': {'name': 'read_webpage',
                   'description': "Read a web page's text in the hidden background browser (nothing "
                                  'opens on screen). Use it for research: open the results web_search '
                                  'found, documentation, articles. JavaScript-heavy pages work.',
                   'parameters': {'type': 'object',
                                  'properties': {'url': {'type': 'string',
                                                         'description': 'The page address.'},
                                                 'max_chars': {'type': 'integer',
                                                               'description': 'How much text to return '
                                                                              '(default 8000).'}},
                                  'required': ['url']}}},
     {'type': 'function',
      'function': {'name': 'get_profile',
                   'description': 'Everything in Settings -> Profile that Friday may use, without any '
                                  "secret: the user's name, bio, interests, goals, links, connected "
                                  "apps and GitHub identities; Friday's own email addresses; and the "
                                  'websites with saved logins (account names only).',
                   'parameters': {'type': 'object', 'properties': {}, 'required': []}}},
     {'type': 'function',
      'function': {'name': 'update_profile',
                   'description': "Change one field of the user's profile in Settings -> Profile -- "
                                  'only when the user asks you to (e.g. "add photography to my '
                                  'interests", "my website is now ada.dev").',
                   'parameters': {'type': 'object',
                                  'properties': {'field': {'type': 'string',
                                                           'description': 'name, dev_names, bio, '
                                                                          'interests, goals, photo, '
                                                                          'connected_apps '
                                                                          '(comma-separated), or '
                                                                          'links.<site> e.g. '
                                                                          'links.github, '
                                                                          'links.website, '
                                                                          'links.linkedin.'},
                                                 'value': {'type': 'string',
                                                           'description': 'The new value (replaces the '
                                                                          'old one; "" clears it).'}},
                                  'required': ['field', 'value']}}},
     {'type': 'function',
      'function': {'name': 'check_email',
                   'description': "Check Friday's own inbox (the email in Settings -> Profile -> "
                                  "Friday's email), spam folder included -- e.g. for a verification "
                                  'code or a "confirm your email" link after signing up to a site. '
                                  'Codes and verification links are pulled out for you.',
                   'parameters': {'type': 'object',
                                  'properties': {'search': {'type': 'string',
                                                            'description': 'Only messages mentioning '
                                                                           'this (a site name, sender '
                                                                           'or word).'},
                                                 'address': {'type': 'string',
                                                             'description': "Which of Friday's "
                                                                            'addresses (default: the '
                                                                            'first).'},
                                                 'unread_only': {'type': 'boolean',
                                                                 'description': 'Only unread '
                                                                                'messages.'},
                                                 'since_hours': {'type': 'integer',
                                                                 'description': 'How far back to look '
                                                                                '(default 48).'},
                                                 'limit': {'type': 'integer',
                                                           'description': 'How many messages at most '
                                                                          '(default 8).'}},
                                  'required': []}}},
     {'type': 'function',
      'function': {'name': 'read_email',
                   'description': "Read one message from Friday's inbox in full (ids come from "
                                  'check_email).',
                   'parameters': {'type': 'object',
                                  'properties': {'message_id': {'type': 'string',
                                                                'description': 'The id shown in '
                                                                               'brackets by '
                                                                               'check_email.'}},
                                  'required': ['message_id']}}},
     {'type': 'function',
      'function': {'name': 'send_email',
                   'description': "Send an email from Friday's own address (Settings -> Profile -> "
                                  "Friday's email). Only when the user asks for it or a task clearly "
                                  'needs it.',
                   'parameters': {'type': 'object',
                                  'properties': {'to': {'type': 'string',
                                                        'description': 'Recipient address(es), '
                                                                       'comma-separated.'},
                                                 'subject': {'type': 'string',
                                                             'description': 'Subject line.'},
                                                 'body': {'type': 'string',
                                                          'description': 'Plain-text message.'},
                                                 'from_address': {'type': 'string',
                                                                  'description': "Which of Friday's "
                                                                                 'addresses (default: '
                                                                                 'the first).'}},
                                  'required': ['to', 'subject', 'body']}}},
     {'type': 'function',
      'function': {'name': 'create_web_account',
                   'description': 'Sign Friday up for an account on a website, in his visible Browser. '
                                  "Uses Friday's own email (Settings -> Profile -> Friday's email) and "
                                  'a strong password he makes up; the login is saved to Profile -> Web '
                                  'passwords BEFORE the form is sent, and you never see the password. '
                                  "Opens the site's sign-up page if needed and fills email / username "
                                  '/ password (+ confirm). It does NOT submit: it tells you which '
                                  'other fields to fill (name, birthday, terms...) with browser_fill / '
                                  'browser_click and which button to press. Then use check_email for '
                                  'the verification code or link. Afterwards browser_login signs in '
                                  'with it.',
                   'parameters': {'type': 'object',
                                  'properties': {'site': {'type': 'string',
                                                          'description': 'The website, e.g. '
                                                                         '"github.com" (empty = the '
                                                                         "site in Friday's tab)."},
                                                 'username': {'type': 'string',
                                                              'description': 'A username to register, '
                                                                             'if the site asks for '
                                                                             'one.'},
                                                 'email': {'type': 'string',
                                                           'description': "Which of Friday's addresses "
                                                                          '(default: the first).'},
                                                 'new_password': {'type': 'boolean',
                                                                  'description': 'Make a fresh '
                                                                                 'password instead of '
                                                                                 'reusing the one '
                                                                                 'already saved for '
                                                                                 'this site and email '
                                                                                 '(e.g. the site '
                                                                                 'rejected it).'}},
                                  'required': []}}},
     {'type': 'function',
      'function': {'name': 'list_ai_models',
                   'description': 'List the AI models and service keys in Settings -> Keys & Connect, '
                                  'by kind (Thinking, Coding, Image Generation, Research ...), with '
                                  "each one's last connection check. Keys are never shown.",
                   'parameters': {'type': 'object',
                                  'properties': {'kind': {'type': 'string',
                                                          'description': 'Only this kind (default: '
                                                                         'all).'}},
                                  'required': []}}},
     {'type': 'function',
      'function': {'name': 'check_ai_models',
                   'description': 'Run the live connection check on the models in Keys & Connect (like '
                                  'its "Check all" button) and report which work.',
                   'parameters': {'type': 'object',
                                  'properties': {'kind': {'type': 'string',
                                                          'description': 'Only this kind (default: '
                                                                         'all).'}},
                                  'required': []}}},
     {'type': 'function',
      'function': {'name': 'add_ai_model',
                   'description': 'Add an AI model / API key to Settings -> Keys & Connect (when the '
                                  'user gives you a key and asks you to add it), then check it.',
                   'parameters': {'type': 'object',
                                  'properties': {'api_key': {'type': 'string',
                                                             'description': 'The key the user gave '
                                                                            'you.'},
                                                 'kind': {'type': 'string',
                                                          'description': 'Thinking, Coding, Planning, '
                                                                         'Review, Image Generation, '
                                                                         'Research, Embedding ... '
                                                                         '(default Thinking).'},
                                                 'model': {'type': 'string',
                                                           'description': 'Model id (default: the '
                                                                          "provider's suggested "
                                                                          'model).'},
                                                 'base_url': {'type': 'string',
                                                              'description': "The provider's API "
                                                                             'address -- needed only '
                                                                             "when the key's provider "
                                                                             "can't be recognised from "
                                                                             'its shape.'},
                                                 'name': {'type': 'string',
                                                          'description': 'Display name (default: the '
                                                                         "provider's name)."}},
                                  'required': ['api_key']}}},
     {'type': 'function',
      'function': {'name': 'remove_ai_model',
                   'description': 'Remove a model from Settings -> Keys & Connect (when the user '
                                  'asks).',
                   'parameters': {'type': 'object',
                                  'properties': {'model': {'type': 'string',
                                                           'description': 'Its name or model id, as '
                                                                          'list_ai_models shows it.'},
                                                 'kind': {'type': 'string',
                                                          'description': 'Its kind, if the same model '
                                                                         'is under several.'}},
                                  'required': ['model']}}},
     {'type': 'function',
      'function': {'name': 'generate_image',
                   'description': "Make an image with the Image Generation panel's engine (the "
                                  "provider chosen there, or Friday's local art renderer) and save it "
                                  "to the panel's output folder.",
                   'parameters': {'type': 'object',
                                  'properties': {'prompt': {'type': 'string',
                                                            'description': 'What to draw, in detail.'},
                                                 'aspect': {'type': 'string',
                                                            'description': '1:1, 16:9, 9:16, 4:3 or '
                                                                           '3:4.'}},
                                  'required': ['prompt']}}},
     {'type': 'function',
      'function': {'name': 'generate_video',
                   'description': "Make a short motion clip with the Video Generation panel's local "
                                  'renderer (title + animated art; not an AI video model) and save it.',
                   'parameters': {'type': 'object',
                                  'properties': {'prompt': {'type': 'string',
                                                            'description': 'The title/brief shown in '
                                                                           'the clip.'},
                                                 'seconds': {'type': 'number', 'description': '1-10.'},
                                                 'style': {'type': 'string',
                                                           'description': 'Mist, Glass, Paper or '
                                                                          'Ember.'},
                                                 'aspect': {'type': 'string',
                                                            'description': '16:9, 1:1 or 9:16.'},
                                                 'motion': {'type': 'string',
                                                            'description': 'Still, Push in, Pan right, '
                                                                           'Orbit or Drift.'}},
                                  'required': ['prompt']}}},
     {'type': 'function',
      'function': {'name': 'set_app_theme',
                   'description': "Switch Friday's whole look (every panel): grey, black or white.",
                   'parameters': {'type': 'object',
                                  'properties': {'theme': {'type': 'string',
                                                           'description': 'grey, black or white.'}},
                                  'required': ['theme']}}},
    {
        "type": "function",
        "function": {
            "name": "remember_project",
            "description": (
                "Record a project in Friday's projects registry: something "
                "being built, a repository that was cloned, or a "
                "brainstormed idea worth keeping. Clones register "
                "themselves automatically; use this for developed work and "
                "ideas, and update_project later as work progresses."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {"type": "string",
                             "description": "The project's name."},
                    "kind": {"type": "string",
                             "enum": ["cloned", "developed", "brainstorm"],
                             "description": "cloned = a repo cloned from "
                                            "somewhere; developed = work "
                                            "being built; brainstorm = an "
                                            "idea (default)."},
                    "path": {"type": "string",
                             "description": "The project's folder on disk, "
                                            "if it has one yet."},
                    "url": {"type": "string",
                            "description": "The git remote URL, if any."},
                    "notes": {"type": "string",
                              "description": "Free text: the idea itself "
                                             "for a brainstorm, progress "
                                             "notes otherwise."},
                    "tags": {"type": "string",
                             "description": "Comma-separated freeform "
                                            "labels, e.g. \"python, "
                                            "client-work\"."},
                    "status": {"type": "string",
                               "enum": ["idea", "active", "paused", "done",
                                        "archived"],
                               "description": "Defaults: brainstorm -> "
                                              "idea, others -> active."},
                },
                "required": ["name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_projects",
            "description": (
                "List Friday's registered projects -- cloned repositories, "
                "work in development, and brainstormed ideas -- optionally "
                "filtered by kind or status. Call this before touching a "
                "project so you know the current ids."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "kind": {"type": "string",
                             "enum": ["cloned", "developed", "brainstorm"],
                             "description": "Optional kind filter."},
                    "status": {"type": "string",
                               "enum": ["idea", "active", "paused", "done",
                                        "archived"],
                               "description": "Optional status filter."},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "update_project",
            "description": (
                "Update a registered project's status, notes, name, path, "
                "URL or tags. Select it by id (from list_projects), a "
                "unique id number (e.g. \"2\" for proj-0002), or its "
                "exact name."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "project": {"type": "string",
                                "description": "Id, id number, or exact "
                                               "name of the project."},
                    "name": {"type": "string",
                             "description": "New display name (optional)."},
                    "status": {"type": "string",
                               "enum": ["idea", "active", "paused", "done",
                                        "archived"],
                               "description": "New status (optional)."},
                    "notes": {"type": "string",
                              "description": "Replacement notes text "
                                             "(optional; replaces, not "
                                             "appends)."},
                    "path": {"type": "string",
                             "description": "The project's folder on disk "
                                            "(optional)."},
                    "url": {"type": "string",
                            "description": "The git remote URL (optional)."},
                    "tags": {"type": "string",
                             "description": "Comma-separated labels "
                                            "(optional)."},
                },
                "required": ["project"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "forget_project",
            "description": (
                "Remove a project from the registry (by id, id number or "
                "exact name). Nothing on disk is deleted -- this only "
                "forgets the record."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "project": {"type": "string",
                                "description": "Id, id number, or exact "
                                               "name of the project."},
                },
                "required": ["project"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_workspace_task",
            "description": (
                "Do a focused, hands-on workspace task with Friday's IDE "
                "Act Script (Agent Mode must be on): build or change a few "
                "files, find out or explain (read-only), run/test/verify "
                "(terminal work), or commit the work -- one action at a "
                "time, checked after each step, pausing before overwrites, "
                "destructive commands or pushes. The focused middle ground "
                "between a single edit (ide_edit_file) and a big multi-step "
                "build (ide_run_act_script). It PAUSES (and says so) when "
                "it needs the user's OK or a missing detail -- ask the user "
                "exactly that question and call this again with resume_id "
                "and their answer."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "task": {"type": "string",
                             "description": "The workspace task in full, in "
                                            "the user's words (include \"go "
                                            "deep\" or \"just do it quickly\" "
                                            "if they said so)."},
                    "effort": {"type": "string",
                               "enum": ["auto", "quick", "guided", "deep"],
                               "description": "auto (default) lets Friday "
                                              "decide; use the explicit "
                                              "level only when the user "
                                              "asked for it."},
                    "resume_id": {"type": "string",
                                  "description": "To continue a paused task: "
                                                 "the id it gave."},
                    "answer": {"type": "string",
                               "description": "With resume_id: the user's "
                                              "answer, in their words."},
                },
                "required": ["task"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "todo_run_task",
            "description": (
                "Do coherent, multi-change work on the to-do list with "
                "Friday's To-Do Act Script: capture or plan a batch of "
                "tasks (dates, priorities, subtasks, lists), clean up or "
                "organize the list (merge duplicates, prioritize, complete "
                "or delete old ones), or review it and report (read-only). "
                "One batch at a time, every task resolved through the store "
                "before anything changes, pausing before deletes and before "
                "touching more than 8 tasks at once. For a single quick "
                "edit (add milk at 5) use the plain todo tools instead. It "
                "PAUSES (and says so) when it needs the user's OK or a "
                "missing detail -- ask the user exactly that question and "
                "call this again with resume_id and their answer."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "task": {"type": "string",
                             "description": "The to-do task in full, in the "
                                            "user's words (include \"go deep\" "
                                            "or \"just do it quickly\" if they "
                                            "said so)."},
                    "effort": {"type": "string",
                               "enum": ["auto", "quick", "guided", "deep"],
                               "description": "auto (default) lets Friday "
                                              "decide; use the explicit "
                                              "level only when the user "
                                              "asked for it."},
                    "resume_id": {"type": "string",
                                  "description": "To continue a paused task: "
                                                 "the id it gave."},
                    "answer": {"type": "string",
                               "description": "With resume_id: the user's "
                                              "answer, in their words."},
                },
                "required": ["task"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_run_dev_task",
            "description": (
                "Carry out a real software build in the open workspace "
                "with Friday's Development Act Script, phase by phase: "
                "full stack (scaffold -> frontend -> backend -> database "
                "-> contracts -> integrate -> verify; a deploy phase is "
                "appended only when the ask asks to deploy), database, "
                "backend or frontend. "
                "Senior-engineer discipline: frontend first against a "
                "mocked API client, one file "
                "per action, hand-written structure skills per phase, "
                "snapshots at every phase boundary, compulsory files "
                "(README.md, .gitignore, dependency manifest) and real "
                "test runs before done. For a small focused change use "
                "ide_workspace_task instead. It PAUSES (and says so) "
                "when it needs the user's OK or a missing detail -- ask "
                "the user exactly that question and call this again with "
                "resume_id and their answer."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "task": {"type": "string",
                             "description": "The build request in full, in "
                                            "the user's words (include \"go "
                                            "deep\" or \"just do it quickly\" "
                                            "if they said so)."},
                    "effort": {"type": "string",
                               "enum": ["auto", "quick", "guided", "deep"],
                               "description": "auto (default) lets Friday "
                                              "decide; use the explicit "
                                              "level only when the user "
                                              "asked for it."},
                    "resume_id": {"type": "string",
                                  "description": "To continue a paused task: "
                                                 "the id it gave."},
                    "answer": {"type": "string",
                               "description": "With resume_id: the user's "
                                              "answer, in their words."},
                },
                "required": ["task"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_get_dev_skill",
            "description": (
                "Read one development structure's skill from the open "
                "workspace, automatically falling back to Friday's own "
                "bundled skills/dev/<structure>/ library when the open "
                "workspace has none (fullstack, database, backend or "
                "frontend). Returns the structure's own .md files IN FULL "
                "(the frontend build roadmap, for example), the DESIGN-SYSTEM "
                "SKILL LIBRARY index -- 13 design systems and 21 UI "
                "trend/motion skills, one line each with its trigger "
                "description -- and the motion component catalog. Indexed "
                "skill BODIES are not included: when the current work "
                "matches a system or a component, read that SKILL.md or "
                ".tsx with ide_read_file and follow it. These are the "
                "user's own engineering standard -- follow them over your "
                "defaults; if nothing exists yet, say so."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "structure": {"type": "string",
                                  "enum": ["fullstack", "database",
                                           "backend", "frontend"],
                                  "description": "Which development "
                                                 "structure's skill to "
                                                 "read."},
                },
                "required": ["structure"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ide_generate_image",
            "description": (
                "Generate a custom AI image for UI styling (hero "
                "artwork, portfolio project thumbnails, product renders, "
                "editorial illustrations, avatars, atmospheric backgrounds) "
                "directly via the AI models listed under Settings -> Image "
                "(Image Generation) and save it inside the open IDE workspace "
                "(e.g. 'assets/hero.png' or 'assets/hero.jpg')."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "prompt": {
                        "type": "string",
                        "description": (
                            "Detailed visual prompt describing subject, "
                            "composition, lighting, colour palette and style."
                        ),
                    },
                    "path": {
                        "type": "string",
                        "description": (
                            "Workspace-relative destination path such as "
                            "'assets/hero.png' or 'assets/project-1.png'."
                        ),
                    },
                    "aspect": {
                        "type": "string",
                        "enum": ["16:9", "4:3", "1:1", "3:4", "9:16"],
                        "description": "Aspect ratio for the generated image.",
                    },
                },
                "required": ["prompt", "path"],
            },
        },
    },
]
