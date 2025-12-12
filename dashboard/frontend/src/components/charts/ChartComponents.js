import React from "react";
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  BarElement,
  ArcElement,
  PointElement,
  LineElement,
  Title,
  Tooltip,
  Legend,
  Filler
} from "chart.js";

import { Bar, Pie, Line } from "react-chartjs-2";

// Enregistrement global Chart.js
ChartJS.register(
  CategoryScale,
  LinearScale,
  BarElement,
  ArcElement,
  PointElement,
  LineElement,
  Title,
  Tooltip,
  Legend,
  Filler
);

// Détection automatique du dark mode
const isDarkMode = window.matchMedia &&
  window.matchMedia("(prefers-color-scheme: dark)").matches;

// Couleurs en fonction du thème
const textColor = isDarkMode ? "#e4e4e4" : "#222";
const gridColor = isDarkMode ? "rgba(255,255,255,0.08)" : "rgba(0,0,0,0.06)";


// ----------------------------------------------------------
//                BAR CHART AMÉLIORÉ
// ----------------------------------------------------------
export const BarChart = ({ data, options, title }) => {
  // Validation des données
  const isValidData = data && 
                     typeof data === 'object' && 
                     Array.isArray(data.labels) && 
                     Array.isArray(data.datasets) && 
                     data.datasets.length > 0 &&
                     data.datasets.every(dataset => 
                       dataset && 
                       typeof dataset === 'object' && 
                       Array.isArray(dataset.data)
                     );

  // Ensure all data values are numbers
  let chartData = isValidData ? {...data} : {
    labels: [],
    datasets: []
  };

  if (isValidData) {
    chartData = {
      ...data,
      datasets: data.datasets.map(dataset => ({
        ...dataset,
        data: dataset.data.map(value => typeof value === 'number' ? value : 0)
      }))
    };
  }

  const defaultOptions = {
    responsive: true,
    maintainAspectRatio: false,

    animation: {
      duration: 1200,
      easing: "easeOutQuint",
    },

    plugins: {
      legend: {
        position: "top",
        labels: {
          color: textColor,
          font: {
            size: 13,
            family: "Inter, Roboto, sans-serif",
            weight: 500,
          },
        },
      },
      title: {
        display: true,
        text: title || "Diagramme en barres",
        color: textColor,
        font: {
          size: 20,
          weight: "bold",
          family: "Inter, Roboto, sans-serif",
        },
        padding: { top: 10, bottom: 25 },
      },
      tooltip: {
        backgroundColor: "rgba(0,0,0,0.75)",
        padding: 12,
        cornerRadius: 8,
        titleColor: "#fff",
        bodyColor: "#ddd",
      },
    },

    scales: {
      x: {
        ticks: { color: textColor, font: { family: "Inter" } },
        grid: { display: false },
      },
      y: {
        ticks: { color: textColor, font: { family: "Inter" } },
        beginAtZero: true,
        grid: { color: gridColor },
      },
    },

    interaction: { intersect: false, mode: "index" },
  };

  return (
    <div style={{ width: "100%", height: "380px" }}>
      <Bar data={chartData} options={{ ...defaultOptions, ...options }} />
    </div>
  );
};


// ----------------------------------------------------------
//                PIE CHART AMÉLIORÉ
// ----------------------------------------------------------
export const PieChart = ({ data, options, title }) => {
  // Validation des données
  const isValidData = data && 
                     typeof data === 'object' && 
                     Array.isArray(data.labels) && 
                     Array.isArray(data.datasets) && 
                     data.datasets.length > 0 &&
                     data.datasets.every(dataset => 
                       dataset && 
                       typeof dataset === 'object' && 
                       Array.isArray(dataset.data)
                     );

  // Ensure all data values are numbers
  let chartData = isValidData ? {...data} : {
    labels: [],
    datasets: []
  };

  if (isValidData) {
    chartData = {
      ...data,
      datasets: data.datasets.map(dataset => ({
        ...dataset,
        data: dataset.data.map(value => typeof value === 'number' ? value : 0)
      }))
    };
  }

  const defaultOptions = {
    responsive: true,
    maintainAspectRatio: false,

    animation: {
      animateRotate: true,
      animateScale: true,
      duration: 1600,
      easing: "easeOutExpo",
    },

    plugins: {
      legend: {
        position: "top",
        labels: {
          padding: 15,
          color: textColor,
          font: {
            size: 14,
            family: "Inter, Roboto, sans-serif",
          },
        },
      },
      title: {
        display: true,
        text: title || "Diagramme circulaire",
        color: textColor,
        font: {
          size: 20,
          weight: "bold",
          family: "Inter",
        },
        padding: { top: 10, bottom: 25 },
      },
    },

    interaction: { intersect: true, mode: "point" },
  };

  return (
    <div style={{ width: "100%", height: "380px" }}>
      <Pie data={chartData} options={{ ...defaultOptions, ...options }} />
    </div>
  );
};


// ----------------------------------------------------------
//                LINE CHART AMÉLIORÉ
// ----------------------------------------------------------
export const LineChart = ({ data, options, title }) => {
  // Validation des données
  const isValidData = data && 
                     typeof data === 'object' && 
                     Array.isArray(data.labels) && 
                     Array.isArray(data.datasets) && 
                     data.datasets.length > 0 &&
                     data.datasets.every(dataset => 
                       dataset && 
                       typeof dataset === 'object' && 
                       Array.isArray(dataset.data)
                     );

  // Ensure all data values are numbers
  let chartData = isValidData ? {...data} : {
    labels: [],
    datasets: []
  };

  if (isValidData) {
    chartData = {
      ...data,
      datasets: data.datasets.map(dataset => ({
        ...dataset,
        data: dataset.data.map(value => typeof value === 'number' ? value : 0)
      }))
    };
  }

  const defaultOptions = {
    responsive: true,
    maintainAspectRatio: false,

    animation: {
      duration: 1500,
      easing: "easeInOutExpo",
    },

    plugins: {
      legend: {
        position: "top",
        labels: {
          color: textColor,
          font: {
            size: 13,
            family: "Inter, Roboto, sans-serif",
          },
        },
      },
      title: {
        display: true,
        text: title || "Graphique linéaire",
        color: textColor,
        font: {
          size: 20,
          weight: "bold",
          family: "Inter",
        },
        padding: { top: 10, bottom: 25 },
      },
      tooltip: {
        backgroundColor: "rgba(0,0,0,0.75)",
        cornerRadius: 8,
        padding: 12,
      },
    },

    scales: {
      x: {
        ticks: { color: textColor, font: { family: "Inter" } },
        grid: { color: gridColor },
      },
      y: {
        beginAtZero: true,
        ticks: { color: textColor, font: { family: "Inter" } },
        grid: { color: gridColor },
      },
    },

    interaction: { intersect: false, mode: "index" },

    elements: {
      line: {
        tension: 0.4,
        borderWidth: 3,
      },
      point: {
        radius: 4,
        hoverRadius: 7,
        hoverBorderWidth: 2,
      },
    },
  };

  return (
    <div style={{ width: "100%", height: "380px" }}>
      <Line data={chartData} options={{ ...defaultOptions, ...options }} />
    </div>
  );
};
