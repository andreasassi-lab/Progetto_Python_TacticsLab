import os
import sqlite3
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any, Dict, List, Optional, Tuple

# 1. GESTIONE PERCORSO E DATABASE (SQLite3)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_FILE = os.path.join(BASE_DIR, "tactics_lab.db")
PlayerRecord = Tuple[int, str, int, str, Optional[int]]
TeamRecord = Tuple[int, str]


def setup_db() -> None:
    """Crea e aggiorna le tabelle SQLite e inserisce i dati iniziali."""
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()

    # Tabella Squadre (categorie)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS squadre (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL UNIQUE
        )
    """)

    # Tabella Giocatori
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS giocatori (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT,
            numero INTEGER,
            ruolo TEXT
        )
    """)

    # Migrazione per database creati prima della gestione squadre
    cursor.execute("PRAGMA table_info(giocatori)")
    player_columns = {row[1] for row in cursor.fetchall()}
    if "id_squadra" not in player_columns:
        cursor.execute("ALTER TABLE giocatori ADD COLUMN id_squadra INTEGER")

    # Tabella Posizioni Step
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS posizioni (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            id_giocatore INTEGER,
            step INTEGER,
            x REAL,
            y REAL
        )
    """)

    # Normalizza i nomi e rimuove duplicati già presenti nel database
    cursor.execute("UPDATE giocatori SET nome = trim(nome)")
    cursor.execute("""
        DELETE FROM posizioni
        WHERE id_giocatore IN (
            SELECT id FROM giocatori
            WHERE id NOT IN (
                SELECT MIN(id)
                FROM giocatori
                GROUP BY lower(nome)
            )
        )
    """)
    cursor.execute("""
        DELETE FROM giocatori
        WHERE id NOT IN (
            SELECT MIN(id)
            FROM giocatori
            GROUP BY lower(nome)
        )
    """)
    cursor.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_giocatori_nome "
        "ON giocatori(nome COLLATE NOCASE)"
    )

    # Popolamento con campioni reali della Serie A Italiana (SuperLega)
    cursor.execute(
        "SELECT COUNT(*) FROM giocatori "
        "WHERE nome COLLATE NOCASE = 'Simone Giannelli'"
    )
    if cursor.fetchone()[0] == 0:
        campioni_serie_a = [
            # Palleggiatori
            ("Simone Giannelli", 6, "Palleggiatore"),
            ("Antoine Brizard", 6, "Palleggiatore"),
            ("Luciano De Cecco", 15, "Palleggiatore"),
            # Schiacciatori
            ("Alessandro Michieletto", 5, "Schiacciatore"),
            ("Daniele Lavia", 15, "Schiacciatore"),
            ("Yuki Ishikawa", 14, "Schiacciatore"),
            ("Yoandy Leal", 9, "Schiacciatore"),
            # Opposti
            ("Yuri Romanò", 16, "Opposto"),
            ("Kamil Rychlicki", 11, "Opposto"),
            ("Jean Patry", 9, "Opposto"),
            # Centrali
            ("Roberto Russo", 19, "Centrale"),
            ("Gianluca Galassi", 11, "Centrale"),
            ("Simone Anzani", 17, "Centrale"),
            # Liberi
            ("Fabio Balaso", 17, "Libero"),
            ("Massimo Colaci", 13, "Libero"),
        ]
        cursor.executemany(
            "INSERT OR IGNORE INTO giocatori (nome, numero, ruolo) "
            "VALUES (?, ?, ?)",
            campioni_serie_a,
        )
        conn.commit()

    conn.close()


# 2. INTERFACCIA GRAFICA (GUI Tkinter)
class TacticsLabApp:
    """Interfaccia Tkinter per gestire squadre, giocatori e rotazioni."""

    def __init__(self, root: tk.Tk) -> None:
        """Inizializza la finestra, lo stato dell'app e i dati dal database."""
        self.root = root
        self.root.title("Tactics-Lab — Serie A Volleyball Edition")
        self.root.geometry("1280x700")
        self.root.minsize(1050, 650)

        self.drag_data: Dict[str, Any] = {"x": 0, "y": 0, "item": None}
        self.player_tokens: Dict[int, str] = {}  # id_giocatore -> tag Canvas
        self.players_data: List[PlayerRecord] = []
        self.teams_data: List[TeamRecord] = []
        self.saved_steps: Dict[str, int] = {}
        self.court_bounds: Tuple[float, float, float, float] = (0, 0, 0, 0)
        self.selected_player_id: Optional[int] = None

        self.create_widgets()
        self.load_teams()
        self.load_players()
        self.refresh_saved_steps()

    def create_widgets(self) -> None:
        """Crea i controlli dell'interfaccia e li collega alle operazioni."""
        # --- PANNELLO LATERALE (Sinistra) ---
        left_frame = ttk.Frame(self.root, padding=10)
        left_frame.pack(side=tk.LEFT, fill=tk.Y)

        ttk.Label(
            left_frame,
            text="Rosa Serie A SuperLega",
            font=("Arial", 11, "bold"),
        ).pack(anchor="w")

        # MODULO CRUD SQUADRE (CATEGORIE)
        ttk.Separator(left_frame, orient="horizontal").pack(
            fill=tk.X, pady=(6, 8)
        )
        ttk.Label(
            left_frame,
            text="Gestione Squadra",
            font=("Arial", 10, "bold"),
        ).pack(anchor="w")

        ttk.Label(left_frame, text="Nome squadra:").pack(anchor="w")
        self.team_name_entry = ttk.Entry(left_frame)
        self.team_name_entry.pack(fill=tk.X, pady=(0, 5))

        self.team_listbox = tk.Listbox(
            left_frame,
            width=34,
            height=3,
            font=("Consolas", 9),
            selectbackground="#2563EB",
        )
        self.team_listbox.pack(fill=tk.X, pady=(0, 5))
        self.team_listbox.bind("<<ListboxSelect>>", self.on_team_select)

        team_crud_frame = ttk.Frame(left_frame)
        team_crud_frame.pack(fill=tk.X, pady=(0, 5))
        ttk.Button(
            team_crud_frame, text="Aggiungi", command=self.create_team
        ).grid(row=0, column=0, padx=(0, 2), sticky="ew")
        ttk.Button(
            team_crud_frame, text="Salva", command=self.update_team
        ).grid(row=0, column=1, padx=2, sticky="ew")
        ttk.Button(
            team_crud_frame, text="Elimina", command=self.delete_team
        ).grid(row=0, column=2, padx=2, sticky="ew")
        ttk.Button(
            team_crud_frame, text="Pulisci", command=self.clear_team_form
        ).grid(row=0, column=3, padx=(2, 0), sticky="ew")
        team_crud_frame.columnconfigure((0, 1, 2, 3), weight=1)

        # MODULO CRUD GIOCATORI
        ttk.Separator(left_frame, orient="horizontal").pack(
            fill=tk.X, pady=(0, 8)
        )
        ttk.Label(
            left_frame,
            text="Gestione Giocatore",
            font=("Arial", 10, "bold"),
        ).pack(anchor="w")

        ttk.Label(left_frame, text="Nome:").pack(anchor="w")
        self.player_name_entry = ttk.Entry(left_frame)
        self.player_name_entry.pack(fill=tk.X, pady=(0, 5))

        ttk.Label(left_frame, text="Numero:").pack(anchor="w")
        self.player_number_entry = ttk.Entry(left_frame)
        self.player_number_entry.pack(fill=tk.X, pady=(0, 5))

        ttk.Label(left_frame, text="Ruolo:").pack(anchor="w")
        self.player_role_combo = ttk.Combobox(
            left_frame,
            values=[
                "Palleggiatore",
                "Schiacciatore",
                "Opposto",
                "Centrale",
                "Libero",
            ],
            state="readonly",
        )
        self.player_role_combo.pack(fill=tk.X, pady=(0, 8))

        ttk.Label(left_frame, text="Squadra:").pack(anchor="w")
        self.player_team_combo = ttk.Combobox(
            left_frame,
            values=[],
            state="readonly",
        )
        self.player_team_combo.pack(fill=tk.X, pady=(0, 8))
        ttk.Button(
            left_frame,
            text="Assegna alla squadra selezionata",
            command=self.assign_player_to_team,
        ).pack(fill=tk.X, pady=(0, 8))

        # FILTRO POSIZIONATO SOPRA LA LISTA
        ttk.Label(
            left_frame,
            text="Filtra rosa per ruolo:",
        ).pack(anchor="w", pady=(0, 2))
        self.role_combo = ttk.Combobox(
            left_frame,
            values=[
                "Tutti",
                "Palleggiatore",
                "Schiacciatore",
                "Opposto",
                "Centrale",
                "Libero",
            ],
            state="readonly",
        )
        self.role_combo.set("Tutti")
        self.role_combo.pack(fill=tk.X, pady=(0, 5))
        self.role_combo.bind("<<ComboboxSelected>>", self.on_filter_change)

        ttk.Label(
            left_frame,
            text="Filtra rosa per squadra:",
        ).pack(anchor="w", pady=(0, 2))
        self.team_filter_combo = ttk.Combobox(
            left_frame,
            values=["Tutte", "Senza squadra"],
            state="readonly",
        )
        self.team_filter_combo.set("Tutte")
        self.team_filter_combo.pack(fill=tk.X, pady=(0, 5))
        self.team_filter_combo.bind(
            "<<ComboboxSelected>>",
            self.on_filter_change,
        )

        # LISTA GIOCATORI
        self.player_listbox = tk.Listbox(
            left_frame,
            width=34,
            height=10,
            font=("Consolas", 9),
            selectbackground="#2563EB",
        )
        self.player_listbox.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        self.player_listbox.bind("<<ListboxSelect>>", self.on_player_select)

        crud_frame = ttk.Frame(left_frame)
        crud_frame.pack(fill=tk.X, pady=(0, 5))

        ttk.Button(
            crud_frame,
            text="Aggiungi",
            command=self.create_player,
        ).grid(row=0, column=0, padx=(0, 3), sticky="ew")
        ttk.Button(
            crud_frame,
            text="Salva",
            command=self.update_player,
        ).grid(row=0, column=1, padx=3, sticky="ew")
        ttk.Button(
            crud_frame,
            text="Elimina",
            command=self.delete_player,
        ).grid(row=0, column=2, padx=3, sticky="ew")
        ttk.Button(
            crud_frame,
            text="Pulisci",
            command=self.clear_player_form,
        ).grid(row=0, column=3, padx=(3, 0), sticky="ew")
        crud_frame.columnconfigure((0, 1, 2, 3), weight=1)

        court_actions = ttk.Frame(left_frame)
        court_actions.pack(fill=tk.X)
        ttk.Button(
            court_actions,
            text="Inserisci in Campo",
            command=self.add_player_to_court,
        ).grid(row=0, column=0, padx=(0, 3), sticky="ew")
        ttk.Button(
            court_actions,
            text="Togli dal Campo",
            command=self.remove_player_from_court,
        ).grid(row=0, column=1, padx=(3, 0), sticky="ew")
        court_actions.columnconfigure((0, 1), weight=1)
        # --- CONTENITORE DESTRO (Campo + Pulsanti in Basso) ---
        right_container = ttk.Frame(self.root, padding=10)
        right_container.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        team_toolbar = ttk.Frame(right_container)
        team_toolbar.pack(side=tk.TOP, fill=tk.X, pady=(0, 5))
        ttk.Label(
            team_toolbar,
            text="Usa il filtro squadra a sinistra:",
        ).pack(side=tk.LEFT, padx=(0, 8))
        ttk.Button(
            team_toolbar,
            text="Inserisci squadra filtrata in Campo",
            command=self.add_team_to_court,
        ).pack(side=tk.LEFT)

        # 1. AREA CAMPO DA GIOCO (Sopra)
        center_frame = ttk.Frame(right_container)
        center_frame.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        self.canvas = tk.Canvas(
            center_frame,
            bg="#1E3A8A",
            highlightthickness=2,
            highlightbackground="#0F172A",
        )
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.canvas.bind("<Configure>", self.draw_court)

        # Eventi Drag & Drop sulle pedine
        self.canvas.tag_bind("player", "<ButtonPress-1>", self.on_token_press)
        self.canvas.tag_bind("player", "<B1-Motion>", self.on_token_drag)

        # 2. PANNELLO CONTROLLI (Sotto il campo)
        bottom_frame = ttk.Frame(right_container, padding=(0, 10, 0, 0))
        bottom_frame.pack(side=tk.BOTTOM, fill=tk.X)

        ttk.Label(bottom_frame, text="Step da salvare:").pack(
            side=tk.LEFT, padx=(5, 3)
        )
        self.save_step_combo = ttk.Combobox(
            bottom_frame,
            values=["Step 1", "Step 2"],
            state="readonly",
            width=8,
        )
        self.save_step_combo.set("Step 1")
        self.save_step_combo.pack(side=tk.LEFT, padx=3)
        ttk.Button(
            bottom_frame,
            text="Salva Step",
            command=self.save_selected_step,
        ).pack(side=tk.LEFT, padx=4)

        ttk.Separator(bottom_frame, orient="vertical").pack(
            side=tk.LEFT, fill="y", padx=15
        )

        ttk.Button(
            bottom_frame,
            text="▶ Riproduci Animazione (Step 1 → 2)",
            command=self.play_animation,
        ).pack(side=tk.LEFT, padx=5)

        ttk.Label(bottom_frame, text="Rotazione salvata:").pack(
            side=tk.LEFT, padx=(15, 4)
        )
        self.saved_step_combo = ttk.Combobox(
            bottom_frame,
            state="readonly",
            width=12,
        )
        self.saved_step_combo.pack(side=tk.LEFT, padx=4)
        self.saved_step_combo.bind(
            "<<ComboboxSelected>>",
            self.load_selected_step,
        )
        ttk.Button(
            bottom_frame,
            text="Elimina Step",
            command=self.delete_saved_step,
        ).pack(side=tk.LEFT, padx=4)

        self.status_label = ttk.Label(
            bottom_frame,
            text="Pronto",
            anchor="e",
        )
        self.status_label.pack(side=tk.RIGHT, padx=5)

    def draw_court(self, event: Optional[Any] = None) -> None:
        """Disegna il campo sfruttando al massimo lo spazio disponibile con il rapporto regolamentare 2:1."""
        self.canvas.delete("court_element")
        cw = self.canvas.winfo_width()
        ch = self.canvas.winfo_height()

        pad_x = 20
        pad_y = 20

        avail_w = max(cw - 2 * pad_x, 100)
        avail_h = max(ch - 2 * pad_y, 50)

        if avail_w / avail_h > 2.0:
            court_h = avail_h
            court_w = court_h * 2.0
        else:
            court_w = avail_w
            court_h = court_w / 2.0

        cx = cw / 2.0
        cy = ch / 2.0

        x1 = cx - (court_w / 2.0)
        x2 = cx + (court_w / 2.0)
        y1 = cy - (court_h / 2.0)
        y2 = cy + (court_h / 2.0)

        self.court_bounds = (x1, y1, x2, y2)

        # Campo Arancione Teraflex
        self.canvas.create_rectangle(
            x1, y1, x2, y2, fill="#E05A47", outline="", tags="court_element"
        )

        # Perimetro (Bianco)
        self.canvas.create_rectangle(
            x1,
            y1,
            x2,
            y2,
            outline="#FFFFFF",
            width=4,
            tags="court_element",
        )

        # Linea di Rete centrale
        self.canvas.create_line(
            cx,
            y1,
            cx,
            y2,
            fill="#FFFFFF",
            width=5,
            tags="court_element",
        )

        # Linee dei 3 Metri (1/6 della lunghezza per lato)
        dist_3m = court_w / 6.0
        self.canvas.create_line(
            cx - dist_3m,
            y1,
            cx - dist_3m,
            y2,
            fill="#FFFFFF",
            width=3,
            tags="court_element",
        )
        self.canvas.create_line(
            cx + dist_3m,
            y1,
            cx + dist_3m,
            y2,
            fill="#FFFFFF",
            width=3,
            tags="court_element",
        )

        self.canvas.tag_raise("player")

    def set_status(self, message: str) -> None:
        """Aggiorna il messaggio nella barra di stato."""
        if hasattr(self, "status_label"):
            self.status_label.configure(text=message)

    def clear_team_form(self) -> None:
        """Pulisce la selezione e il campo della squadra."""
        self.team_listbox.selection_clear(0, tk.END)
        self.team_name_entry.delete(0, tk.END)

    def clear_player_form(self) -> None:
        """Pulisce la selezione e i campi del giocatore."""
        self.player_listbox.selection_clear(0, tk.END)
        self.selected_player_id = None
        self.player_name_entry.delete(0, tk.END)
        self.player_number_entry.delete(0, tk.END)
        self.player_role_combo.set("")
        self.player_team_combo.set("")

    def load_teams(self) -> None:
        """Carica le squadre/categorie nel modulo CRUD."""
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute("SELECT id, nome FROM squadre ORDER BY nome")
        self.teams_data = cursor.fetchall()
        conn.close()

        self.team_listbox.delete(0, tk.END)
        for team_id, nome in self.teams_data:
            self.team_listbox.insert(tk.END, nome)

        team_names = [nome for _, nome in self.teams_data]
        self.player_team_combo.configure(values=team_names)
        if team_names:
            if self.player_team_combo.get() not in team_names:
                self.player_team_combo.set("")
        else:
            self.player_team_combo.set("")

        current_filter = self.team_filter_combo.get()
        filter_values = ["Tutte", "Senza squadra"] + team_names
        self.team_filter_combo.configure(values=filter_values)
        if current_filter not in filter_values:
            self.team_filter_combo.set("Tutte")
        self.set_status(f"{len(self.teams_data)} squadre disponibili")

    def get_selected_team(self) -> Optional[TeamRecord]:
        """Restituisce la squadra selezionata nella lista."""
        selection = self.team_listbox.curselection()
        if not selection:
            return None
        return self.teams_data[selection[0]]

    def on_team_select(self, event: Optional[Any] = None) -> None:
        """Mostra e prepara per l'assegnazione la squadra selezionata."""
        team = self.get_selected_team()
        if not team:
            return
        self.team_name_entry.delete(0, tk.END)
        self.team_name_entry.insert(0, team[1])
        self.player_team_combo.set(team[1])

    def create_team(self) -> None:
        """Inserisce una nuova squadra/categoria."""
        nome = self.team_name_entry.get().strip()
        if not nome:
            messagebox.showwarning("Attenzione", "Inserisci il nome della squadra.")
            return

        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        try:
            cursor.execute("INSERT INTO squadre (nome) VALUES (?)", (nome,))
            conn.commit()
        except sqlite3.IntegrityError:
            conn.close()
            messagebox.showwarning("Attenzione", "Esiste già una squadra con questo nome.")
            return
        conn.close()

        self.load_teams()
        self.team_name_entry.delete(0, tk.END)
        self.set_status(f"Squadra aggiunta: {nome}")
        messagebox.showinfo("Inserita", "Squadra inserita con successo.")

    def update_team(self) -> None:
        """Modifica una squadra/categoria selezionata."""
        team = self.get_selected_team()
        if not team:
            messagebox.showwarning("Attenzione", "Seleziona una squadra dalla lista.")
            return
        nome = self.team_name_entry.get().strip()
        if not nome:
            messagebox.showwarning("Attenzione", "Inserisci il nome della squadra.")
            return

        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        try:
            cursor.execute(
                "UPDATE squadre SET nome = ? WHERE id = ?",
                (nome, team[0]),
            )
            conn.commit()
        except sqlite3.IntegrityError:
            conn.close()
            messagebox.showwarning("Attenzione", "Esiste già una squadra con questo nome.")
            return
        conn.close()

        self.load_teams()
        self.set_status(f"Squadra salvata: {nome}")
        messagebox.showinfo("Modificata", "Squadra modificata con successo.")

    def delete_team(self) -> None:
        """Elimina una squadra e scollega i giocatori associati."""
        team = self.get_selected_team()
        if not team:
            messagebox.showwarning("Attenzione", "Seleziona una squadra dalla lista.")
            return
        if not messagebox.askyesno(
            "Conferma eliminazione",
            f"Vuoi eliminare la squadra \"{team[1]}\"?",
        ):
            return

        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE giocatori SET id_squadra = NULL WHERE id_squadra = ?",
            (team[0],),
        )
        cursor.execute("DELETE FROM squadre WHERE id = ?", (team[0],))
        conn.commit()
        conn.close()

        self.load_teams()
        self.team_name_entry.delete(0, tk.END)
        self.load_players(self.role_combo.get())
        self.set_status(f"Squadra eliminata: {team[1]}")
        messagebox.showinfo("Eliminata", "Squadra eliminata con successo.")

    def load_players(
        self,
        selected_role: Optional[str] = None,
        selected_team: Optional[str] = None,
    ) -> None:
        """Carica i giocatori applicando i filtri per ruolo e squadra."""
        if selected_role is None:
            selected_role = self.role_combo.get()
        if selected_team is None:
            selected_team = self.team_filter_combo.get()

        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        query = (
            "SELECT id, nome, numero, ruolo, id_squadra "
            "FROM giocatori WHERE 1 = 1"
        )
        params = []
        if selected_role != "Tutti":
            query += " AND ruolo = ?"
            params.append(selected_role)
        if selected_team == "Senza squadra":
            query += " AND id_squadra IS NULL"
        elif selected_team != "Tutte":
            team_id = next(
                (
                    team_id
                    for team_id, nome in self.teams_data
                    if nome == selected_team
                ),
                None,
            )
            if team_id is None:
                self.team_filter_combo.set("Tutte")
            else:
                query += " AND id_squadra = ?"
                params.append(team_id)
        query += " ORDER BY nome COLLATE NOCASE"
        cursor.execute(query, params)

        self.players_data = cursor.fetchall()
        conn.close()

        self.player_listbox.delete(0, tk.END)
        team_names = {team_id: nome for team_id, nome in self.teams_data}
        for p in self.players_data:
            team_name = team_names.get(p[4], "Senza squadra")
            self.player_listbox.insert(
                tk.END,
                f"#{p[2]:<2} {p[1]} ({p[3]} - {team_name})",
            )
        filters = []
        if selected_role != "Tutti":
            filters.append(f"ruolo {selected_role}")
        if selected_team != "Tutte":
            filters.append(f"squadra {selected_team.lower()}")
        description = ", ".join(filters) if filters else "nessun filtro"
        self.set_status(
            f"{len(self.players_data)} risultati — {description}"
        )

    def on_filter_change(self, event: Optional[Any] = None) -> None:
        """Ricarica la lista quando cambia il filtro ruolo o squadra."""
        self.load_players()

    def on_player_select(self, event: Optional[Any] = None) -> None:
        """Carica i dati del giocatore selezionato nei campi CRUD."""
        player = self.get_selected_player()
        if not player:
            return

        _, nome, numero, ruolo, id_squadra = player
        self.selected_player_id = player[0]
        self.player_name_entry.delete(0, tk.END)
        self.player_name_entry.insert(0, nome)
        self.player_number_entry.delete(0, tk.END)
        self.player_number_entry.insert(0, str(numero))
        self.player_role_combo.set(ruolo)
        team_name = ""
        for team_id, nome_squadra in self.teams_data:
            if team_id == id_squadra:
                team_name = nome_squadra
                break
        self.player_team_combo.set(team_name)

    def get_selected_player(self) -> Optional[PlayerRecord]:
        """Restituisce il giocatore selezionato nella lista."""
        selection = self.player_listbox.curselection()
        if selection:
            player = self.players_data[selection[0]]
            self.selected_player_id = player[0]
            return player

        if self.selected_player_id is not None:
            for player in self.players_data:
                if player[0] == self.selected_player_id:
                    return player

        return None

    def get_player_form_data(
        self,
    ) -> Optional[Tuple[str, int, str, Optional[int]]]:
        """Valida e restituisce i dati inseriti nel modulo CRUD."""
        nome = self.player_name_entry.get().strip()
        numero_text = self.player_number_entry.get().strip()
        ruolo = self.player_role_combo.get().strip()
        squadra = self.player_team_combo.get().strip()

        if not nome:
            messagebox.showwarning("Attenzione", "Inserisci il nome del giocatore.")
            return None
        if not numero_text:
            messagebox.showwarning("Attenzione", "Inserisci il numero di maglia.")
            return None
        try:
            numero = int(numero_text)
        except ValueError:
            messagebox.showwarning("Attenzione", "Il numero di maglia deve essere un numero intero.")
            return None
        if numero < 0:
            messagebox.showwarning("Attenzione", "Il numero di maglia non può essere negativo.")
            return None
        if not ruolo:
            messagebox.showwarning("Attenzione", "Seleziona il ruolo del giocatore.")
            return None

        id_squadra = None
        for team_id, nome_squadra in self.teams_data:
            if nome_squadra == squadra:
                id_squadra = team_id
                break

        return nome, numero, ruolo, id_squadra

    def create_player(self) -> None:
        """Inserisce un nuovo giocatore nel database."""
        data = self.get_player_form_data()
        if not data:
            return

        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id FROM giocatori "
            "WHERE lower(trim(nome)) = lower(trim(?))",
            (data[0],),
        )
        existing = cursor.fetchone()
        if existing:
            conn.close()
            messagebox.showwarning(
                "Giocatore già presente",
                f"Esiste già un giocatore chiamato \"{data[0]}\".",
            )
            return

        try:
            cursor.execute(
                "INSERT INTO giocatori (nome, numero, ruolo, id_squadra) "
                "VALUES (?, ?, ?, ?)",
                data,
            )
            conn.commit()
        except sqlite3.IntegrityError:
            conn.close()
            messagebox.showwarning(
                "Giocatore già presente",
                f"Esiste già un giocatore chiamato \"{data[0]}\".",
            )
            return
        conn.close()

        self.load_players(self.role_combo.get())
        self.clear_player_form()
        self.set_status("Giocatore aggiunto alla rosa")
        messagebox.showinfo("Inserito", "Giocatore inserito con successo.")

    def assign_player_to_team(self) -> None:
        """Assegna il giocatore selezionato alla squadra scelta."""
        player = self.get_selected_player()
        if not player:
            messagebox.showwarning(
                "Attenzione",
                "Seleziona prima un giocatore dalla lista.",
            )
            return

        team_name = self.player_team_combo.get().strip()
        team_id = None
        if team_name:
            for candidate_id, candidate_name in self.teams_data:
                if candidate_name == team_name:
                    team_id = candidate_id
                    break

        # Supporta la selezione dalla lista Gestione Squadra o dal relativo
        # campo nome, oltre al menu Squadra del giocatore.
        if team_id is None:
            selected_team = self.get_selected_team()
            if selected_team:
                team_id, team_name = selected_team
            else:
                form_team_name = self.team_name_entry.get().strip()
                for candidate_id, candidate_name in self.teams_data:
                    if candidate_name.casefold() == form_team_name.casefold():
                        team_id, team_name = candidate_id, candidate_name
                        break

        if team_id is None:
            messagebox.showwarning(
                "Attenzione",
                "Seleziona una squadra dal menu Squadra o dalla lista "
                "Gestione Squadra.",
            )
            return

        self.player_team_combo.set(team_name)

        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE giocatori SET id_squadra = ? WHERE id = ?",
            (team_id, player[0]),
        )
        conn.commit()
        conn.close()

        self.load_players(self.role_combo.get())
        self.set_status(
            f"{player[1]} assegnato alla squadra {team_name}"
        )
        messagebox.showinfo(
            "Squadra assegnata",
            f"{player[1]} è stato assegnato alla squadra \"{team_name}\".",
        )

    def update_player(self) -> None:
        """Modifica il giocatore selezionato nel database."""
        player = self.get_selected_player()
        if not player:
            messagebox.showwarning("Attenzione", "Seleziona un giocatore dalla lista.")
            return
        data = self.get_player_form_data()
        if not data:
            return

        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id FROM giocatori "
            "WHERE lower(trim(nome)) = lower(trim(?)) AND id <> ?",
            (data[0], player[0]),
        )
        existing = cursor.fetchone()
        if existing:
            conn.close()
            messagebox.showwarning(
                "Giocatore già presente",
                f"Esiste già un altro giocatore chiamato \"{data[0]}\".",
            )
            return

        try:
            cursor.execute(
                "UPDATE giocatori SET nome = ?, numero = ?, ruolo = ?, "
                "id_squadra = ? WHERE id = ?",
                (*data, player[0]),
            )
            conn.commit()
        except sqlite3.IntegrityError:
            conn.close()
            messagebox.showwarning(
                "Giocatore già presente",
                f"Esiste già un altro giocatore chiamato \"{data[0]}\".",
            )
            return
        conn.close()

        self.load_players(self.role_combo.get())
        squadra_name = self.player_team_combo.get().strip() or "Senza squadra"
        self.set_status(
            f"Giocatore salvato: {data[0]} — squadra: {squadra_name}"
        )
        messagebox.showinfo("Modificato", "Giocatore modificato con successo.")

    def delete_player(self) -> None:
        """Cancella il giocatore selezionato e le relative posizioni."""
        player = self.get_selected_player()
        if not player:
            messagebox.showwarning("Attenzione", "Seleziona un giocatore dalla lista.")
            return

        if not messagebox.askyesno(
            "Conferma eliminazione",
            f"Vuoi eliminare \"{player[1]}\"?",
        ):
            return

        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute("DELETE FROM posizioni WHERE id_giocatore = ?", (player[0],))
        cursor.execute("DELETE FROM giocatori WHERE id = ?", (player[0],))
        conn.commit()
        conn.close()

        if player[0] in self.player_tokens:
            tag = self.player_tokens.pop(player[0])
            self.canvas.delete(tag)

        self.load_players(self.role_combo.get())
        self.clear_player_form()
        self.set_status(f"Giocatore eliminato: {player[1]}")
        messagebox.showinfo("Eliminato", "Giocatore eliminato con successo.")

    def remove_player_from_court(self) -> None:
        """Toglie la pedina dal campo senza eliminare il giocatore dal DB."""
        player = self.get_selected_player()
        if not player:
            messagebox.showwarning(
                "Attenzione",
                "Seleziona un giocatore dalla lista.",
            )
            return

        player_id = player[0]
        if player_id not in self.player_tokens:
            messagebox.showinfo(
                "Info",
                f"{player[1]} non è presente sul campo.",
            )
            return

        tag = self.player_tokens.pop(player_id)
        self.canvas.delete(tag)
        self.set_status(
            f"{player[1]} tolto dal campo — resta presente nel database"
        )

    def add_player_to_court(self) -> None:
        """Aggiunge la pedina del giocatore selezionato al campo."""
        player = self.get_selected_player()
        if not player:
            return
        p_id, nome, numero, ruolo, id_squadra = player

        if p_id in self.player_tokens:
            messagebox.showinfo("Info", "Giocatore già presente sul campo!")
            return

        x1, y1, x2, y2 = self.court_bounds
        cx = x1 + 40
        cy = y1 + 40 + (len(self.player_tokens) * 38)
        self.draw_player_token(p_id, numero, ruolo, cx, cy)

    def add_team_to_court(self) -> None:
        """Aggiunge in campo tutti i giocatori della squadra filtrata."""
        team_name = self.team_filter_combo.get().strip()
        if team_name in ("", "Tutte", "Senza squadra"):
            messagebox.showwarning(
                "Seleziona una squadra",
                "Scegli una squadra nel filtro squadra prima di inserirla "
                "in campo.",
            )
            return

        team_id = next(
            (
                team_id
                for team_id, nome in self.teams_data
                if nome == team_name
            ),
            None,
        )
        if team_id is None:
            messagebox.showwarning(
                "Squadra non trovata",
                "La squadra selezionata non è più disponibile.",
            )
            return

        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id, numero, ruolo FROM giocatori "
            "WHERE id_squadra = ? ORDER BY numero, nome COLLATE NOCASE",
            (team_id,),
        )
        players = cursor.fetchall()
        conn.close()

        if not players:
            messagebox.showinfo(
                "Squadra vuota",
                f"La squadra {team_name} non ha giocatori da inserire.",
            )
            return

        x1, y1, x2, y2 = self.court_bounds
        court_height = y2 - y1
        half_court_width = (x2 - x1) / 2
        row_count = (len(players) + 2) // 3
        added = 0

        for index, (player_id, number, role) in enumerate(players):
            if player_id in self.player_tokens:
                continue
            column = index % 3
            row = index // 3
            x = x1 + half_court_width * (column + 0.5) / 3
            y = y1 + court_height * (row + 1) / (row_count + 1)
            self.draw_player_token(player_id, number, role, x, y)
            added += 1

        self.set_status(
            f"{team_name}: {added} giocatori inseriti in campo"
        )

    def draw_player_token(
        self,
        player_id: int,
        number: int,
        role: str,
        x: float,
        y: float,
    ) -> None:
        """Disegna una pedina alle coordinate indicate."""
        tag_id = f"player_{player_id}"

        # Assegnazione colore in base al ruolo
        role_colors = {
            "Libero": "#F59E0B",  # Giallo
            "Palleggiatore": "#2563EB",  # Blu Vivo
            "Schiacciatore": "#10B981",  # Verde Smeraldo
            "Opposto": "#DC2626",  # Rosso
            "Centrale": "#0F172A",  # Blu Scuro
        }
        token_color = role_colors.get(role, "#0F172A")

        self.canvas.create_oval(
            x - 18,
            y - 18,
            x + 18,
            y + 18,
            fill=token_color,
            outline="#FFFFFF",
            width=3,
            tags=("player", tag_id),
        )
        self.canvas.create_text(
            x,
            y,
            text=str(number),
            fill="#FFFFFF",
            font=("Arial", 11, "bold"),
            tags=("player", tag_id),
        )

        self.player_tokens[player_id] = tag_id

    def refresh_saved_steps(self, selected_step: Optional[int] = None) -> None:
        """Aggiorna il menu con gli step presenti nel database."""
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute("SELECT DISTINCT step FROM posizioni ORDER BY step")
        steps = [row[0] for row in cursor.fetchall()]
        conn.close()

        self.saved_steps = {f"Step {step}": step for step in steps}
        labels = list(self.saved_steps)
        self.saved_step_combo.configure(values=labels)

        selected_label = f"Step {selected_step}" if selected_step is not None else ""
        if selected_label not in self.saved_steps:
            selected_label = self.saved_step_combo.get()
        if selected_label not in self.saved_steps:
            selected_label = ""
        self.saved_step_combo.set(selected_label)

    def load_selected_step(self, event: Optional[Any] = None) -> None:
        """Applica sul campo la rotazione salvata selezionata."""
        step_num = self.saved_steps.get(self.saved_step_combo.get())
        if step_num is None:
            return

        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute(
            "SELECT g.id, g.numero, g.ruolo, p.x, p.y "
            "FROM posizioni p "
            "JOIN giocatori g ON g.id = p.id_giocatore "
            "WHERE p.step = ?",
            (step_num,),
        )
        positions = cursor.fetchall()
        conn.close()

        if not positions:
            messagebox.showwarning(
                "Rotazione vuota",
                f"Non ci sono posizioni salvate per lo Step {step_num}.",
            )
            return

        saved_player_ids = {row[0] for row in positions}
        for player_id in list(self.player_tokens):
            if player_id not in saved_player_ids:
                self.canvas.delete(self.player_tokens.pop(player_id))

        for player_id, number, role, x, y in positions:
            tag = self.player_tokens.get(player_id)
            items = self.canvas.find_withtag(tag) if tag else ()
            if items:
                bbox = self.canvas.bbox(items[0])
                current_x = (bbox[0] + bbox[2]) / 2
                current_y = (bbox[1] + bbox[3]) / 2
                self.canvas.move(tag, x - current_x, y - current_y)
            else:
                self.player_tokens.pop(player_id, None)
                self.draw_player_token(player_id, number, role, x, y)

        self.set_status(f"Rotazione Step {step_num} caricata")

    def delete_saved_step(self) -> None:
        """Elimina esclusivamente lo step attualmente selezionato."""
        step_num = self.saved_steps.get(self.saved_step_combo.get())
        if step_num is None:
            messagebox.showwarning(
                "Nessuno step selezionato",
                "Seleziona uno step salvato da eliminare.",
            )
            return

        if not messagebox.askyesno(
            "Conferma eliminazione",
            f"Vuoi eliminare il salvataggio dello Step {step_num}?",
        ):
            return

        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute("DELETE FROM posizioni WHERE step = ?", (step_num,))
        conn.commit()
        conn.close()

        self.refresh_saved_steps()
        self.set_status(f"Salvataggio Step {step_num} eliminato")
        messagebox.showinfo(
            "Step eliminato",
            f"Il salvataggio dello Step {step_num} è stato eliminato.",
        )

    def save_selected_step(self) -> None:
        """Salva la rotazione usando lo step scelto nel menu."""
        selected = self.save_step_combo.get()
        try:
            step_num = int(selected.split()[-1])
        except (ValueError, IndexError):
            messagebox.showwarning(
                "Nessuno step selezionato",
                "Seleziona lo step da salvare.",
            )
            return
        self.save_step(step_num)

    def on_token_press(self, event: Any) -> None:
        """Gestisce il click del mouse su una pedina."""
        item = self.canvas.find_closest(event.x, event.y)[0]
        tags = self.canvas.gettags(item)
        for t in tags:
            if t.startswith("player_"):
                self.drag_data["item"] = t
                self.drag_data["x"] = event.x
                self.drag_data["y"] = event.y
                break

    def on_token_drag(self, event: Any) -> None:
        """Gestisce il trascinamento (Drag) della pedina sul campo."""
        if not self.drag_data["item"]:
            return
        dx = event.x - self.drag_data["x"]
        dy = event.y - self.drag_data["y"]

        self.canvas.move(self.drag_data["item"], dx, dy)
        self.drag_data["x"] = event.x
        self.drag_data["y"] = event.y

    def save_step(self, step_num: int) -> None:
        """Salva le coordinate X, Y delle pedine nel DB per lo Step specificato."""
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute("DELETE FROM posizioni WHERE step = ?", (step_num,))

        for p_id, tag in self.player_tokens.items():
            items = self.canvas.find_withtag(tag)
            if items:
                bbox = self.canvas.bbox(items[0])
                x = (bbox[0] + bbox[2]) / 2
                y = (bbox[1] + bbox[3]) / 2
                cursor.execute(
                    "INSERT INTO posizioni (id_giocatore, step, x, y) VALUES"
                    " (?, ?, ?, ?)",
                    (p_id, step_num, x, y),
                )

        conn.commit()
        conn.close()
        self.refresh_saved_steps(step_num)
        if self.saved_steps.get(self.saved_step_combo.get()) == step_num:
            self.load_selected_step()
        messagebox.showinfo(
            "Salvato",
            f"Posizioni per lo Step {step_num} salvate con successo!",
        )

    def play_animation(self) -> None:
        """Calcola e riproduce lo spostamento fluido dei giocatori dallo Step 1 allo Step 2."""
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()

        cursor.execute(
            "SELECT id_giocatore, x, y FROM posizioni WHERE step = 1"
        )
        step1 = {row[0]: (row[1], row[2]) for row in cursor.fetchall()}

        cursor.execute(
            "SELECT id_giocatore, x, y FROM posizioni WHERE step = 2"
        )
        step2 = {row[0]: (row[1], row[2]) for row in cursor.fetchall()}
        conn.close()

        if not step1 or not step2:
            messagebox.showwarning(
                "Attenzione",
                "Devi prima salvare le posizioni sia per lo Step 1 che per"
                " lo Step 2!",
            )
            return

        for p_id, (x1, y1) in step1.items():
            if p_id in self.player_tokens:
                tag = self.player_tokens[p_id]
                items = self.canvas.find_withtag(tag)
                bbox = self.canvas.bbox(items[0])
                curr_x = (bbox[0] + bbox[2]) / 2
                curr_y = (bbox[1] + bbox[3]) / 2
                self.canvas.move(tag, x1 - curr_x, y1 - curr_y)

        frames = 60
        delay_ms = 40

        def animate_frame(frame_count: int) -> None:
            """Avanza di un fotogramma l'animazione fra le rotazioni."""
            if frame_count > frames:
                return
            for p_id, (x2, y2) in step2.items():
                if p_id in step1 and p_id in self.player_tokens:
                    x1, y1 = step1[p_id]
                    dx = (x2 - x1) / frames
                    dy = (y2 - y1) / frames
                    tag = self.player_tokens[p_id]
                    self.canvas.move(tag, dx, dy)
            self.root.after(delay_ms, lambda: animate_frame(frame_count + 1))

        self.root.after(300, lambda: animate_frame(1))


if __name__ == "__main__":
    setup_db()
    root = tk.Tk()
    app = TacticsLabApp(root)
    root.mainloop()